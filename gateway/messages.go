package main

import (
	"bytes"
	"compress/gzip"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"
	"time"
)

// Only a request addressed to the native HTTPS origin may carry a
// subscription header. The offline executable uses loopback fixtures.
func nativeHeaders(out, in *http.Request) bool {
	if out.URL.Scheme == "http" && out.URL.Hostname() == "127.0.0.1" {
		if in.Header.Get("X-Api-Key") == "mock-native" {
			out.Header.Set("X-Api-Key", "mock-native")
			return true
		}
		if in.Header.Get("Authorization") == "Bearer mock-native" {
			out.Header.Set("Authorization", "Bearer mock-native")
			out.Header.Set("Anthropic-Beta", in.Header.Get("Anthropic-Beta"))
			return true
		}
		return false
	}
	if out.URL.Scheme != "https" || out.URL.Host != "api.anthropic.com" || out.URL.User != nil ||
		len(in.Header.Values("X-Api-Key")) != 0 || len(in.Header.Values("Authorization")) != 1 ||
		len(in.Header.Values("Anthropic-Version")) != 1 || in.Header.Get("Anthropic-Version") != "2023-06-01" {
		return false
	}
	bearer, ok := strings.CutPrefix(in.Header.Get("Authorization"), "Bearer ")
	if !ok || bearer == "" || strings.ContainsAny(bearer, " ,\t\r\n") {
		return false
	}
	oauth := false
	for _, line := range in.Header.Values("Anthropic-Beta") {
		for _, feature := range strings.Split(line, ",") {
			if strings.HasPrefix(strings.TrimSpace(feature), "oauth-") {
				oauth = true
			}
		}
	}
	if !oauth {
		return false
	}
	for _, name := range []string{"Authorization", "Anthropic-Beta", "Anthropic-Version"} {
		out.Header[name] = in.Header.Values(name)
	}
	if in.URL.RawQuery == "beta=true" {
		out.URL.RawQuery = "beta=true"
	}
	return true
}

func reject(w http.ResponseWriter, status int) {
	if status >= 400 && status < 500 {
		w.Header().Set("X-Should-Retry", "false")
	}
	http.Error(w, "OpenCCModels blocked this request", status)
}

const unsignedReasoning = "OpenCCModels found unsigned reasoning in this conversation. Nothing was sent. Run setup to allow omitting unsigned reasoning from earlier turns, or use /model to return to the previous provider."

// Adapt only the request copy. An ordinary user message closes the previous
// turn. A tool result alone continues it, so its thinking must stay intact.
func claudeHistory(raw json.RawMessage, omit bool) (json.RawMessage, string) {
	if len(raw) == 0 {
		return raw, ""
	}
	const invalid = "OpenCCModels cannot safely adapt this conversation for Claude. Nothing was sent. Use the previous provider or start a new Claude session."
	var turns []json.RawMessage
	if json.Unmarshal(raw, &turns) != nil {
		return nil, invalid
	}
	completed, changed := false, false
	for i := len(turns) - 1; i >= 0; i-- {
		var turn map[string]json.RawMessage
		if json.Unmarshal(turns[i], &turn) != nil {
			return nil, invalid
		}
		content := turn["content"]
		if len(content) == 0 {
			continue
		}
		if string(turn["role"]) == `"user"` && !completed {
			if content[0] == '"' {
				completed = true
				continue
			}
			var parts []struct{ Type string }
			if json.Unmarshal(content, &parts) != nil {
				return nil, invalid
			}
			for _, part := range parts {
				if part.Type == "tool_result" {
					completed = false
					break
				}
				if part.Type == "text" {
					completed = true
				}
			}
			continue
		}
		if string(turn["role"]) != `"assistant"` || content[0] == '"' {
			continue
		}
		var blocks []json.RawMessage
		if json.Unmarshal(content, &blocks) != nil {
			return nil, invalid
		}
		kept := blocks[:0]
		for _, block := range blocks {
			var meta struct{ Type, Signature string }
			if json.Unmarshal(block, &meta) != nil {
				return nil, invalid
			}
			if meta.Type == "thinking" && strings.TrimSpace(meta.Signature) == "" {
				if !omit {
					return nil, unsignedReasoning
				}
				if !completed {
					return nil, invalid
				}
				continue
			}
			kept = append(kept, block)
		}
		if len(kept) != len(blocks) {
			if len(kept) == 0 {
				return nil, invalid
			}
			turn["content"], _ = json.Marshal(kept)
			turns[i], _ = json.Marshal(turn)
			changed = true
		}
	}
	if changed {
		raw, _ = json.Marshal(turns)
	}
	return raw, ""
}

func (s *gateway) messages(w http.ResponseWriter, r *http.Request) {
	count := r.URL.Path == "/v1/messages/count_tokens"
	if r.Method != "POST" || (!count && r.URL.Path != "/v1/messages") {
		reject(w, 404)
		return
	}
	var input io.Reader = http.MaxBytesReader(w, r.Body, 32<<20)
	switch r.Header.Get("Content-Encoding") {
	case "gzip":
		gz, err := gzip.NewReader(input)
		if err != nil {
			reject(w, 400)
			return
		}
		defer gz.Close()
		input = gz
	case "":
	default:
		reject(w, 415)
		return
	}
	b, err := io.ReadAll(io.LimitReader(input, (32<<20)+1))
	var body map[string]json.RawMessage
	var id string
	if err != nil || len(b) > 32<<20 || json.Unmarshal(b, &body) != nil || json.Unmarshal(body["model"], &id) != nil {
		reject(w, 400)
		return
	}
	session := r.Header.Get("X-Claude-Code-Session-Id")
	if len(r.Header.Values("X-Claude-Code-Session-Id")) != 1 || !validSession.MatchString(session) {
		reject(w, 400)
		return
	}
	s.mu.Lock()
	slot, model := s.route(id)
	_, known := s.binding(session)
	allowed := known && slot >= 0 && !(slot == 2 && count) && (!s.Frozen || (slot == 0 && s.grant == session && id == "claude-sonnet-4-6"))
	key := ""
	if allowed && slot > 0 {
		key = s.credential(slot)
		allowed = key != ""
	}
	if allowed && !s.Frozen {
		allowed = s.admit(session, id, slot)
	}
	if !allowed {
		s.mu.Unlock()
		reject(w, 403)
		return
	}
	migrating := s.Frozen && !count
	if migrating {
		s.grant = ""
	}
	mixed := slot == 0 && !s.Sessions[session].NativeOnly
	omit := s.OmitUnsignedThinking
	revision := s.Sessions[session].Revision
	s.active++
	s.mu.Unlock()
	var sample speed
	defer func() {
		s.mu.Lock()
		defer s.mu.Unlock()
		s.active--
		// Background requests can overlap a turn. Publish on completion only,
		// and never carry a late result across a model change.
		rec, ok := s.Sessions[session]
		if ok && !count && !migrating && rec.Revision == revision && rec.Model == id {
			rec.last = sample
			s.Sessions[session] = rec
		}
	}()
	if mixed {
		history, reason := claudeHistory(body["messages"], omit)
		// The CLI can resubmit the same turn without the incompatible block.
		// Keep the rejection across retries, model switches and restarts.
		s.mu.Lock()
		rec := s.Sessions[session]
		if rec.UnsignedReasoning && !omit {
			reason = unsignedReasoning
		} else if reason == unsignedReasoning {
			rec.UnsignedReasoning = true
			s.Sessions[session] = rec
			if !s.save() {
				s.Frozen = true
			}
		}
		s.mu.Unlock()
		if reason != "" {
			w.Header().Set("X-Should-Retry", "false")
			http.Error(w, reason, http.StatusBadRequest)
			return
		}
		if history != nil {
			body["messages"] = history
		}
	}
	body["model"], _ = json.Marshal(model)
	payload, err := json.Marshal(body)
	if err != nil {
		reject(w, 400)
		return
	}
	req, err := http.NewRequestWithContext(r.Context(), "POST", s.origins[slot]+r.URL.Path, bytes.NewReader(payload))
	if err != nil {
		reject(w, 500)
		return
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("Anthropic-Version", "2023-06-01")
	if slot == 0 {
		if !nativeHeaders(req, r) {
			reject(w, 401)
			return
		}
	} else {
		auth(req, slot, key)
		if slot == 1 && !count {
			req.Header.Set("X-CI-Model-Lock", "1")
		}
		if slot == 2 {
			req.Header.Set("CommandCode-Session-Id", session)
		}
	}
	res, err := s.client.Do(req)
	if err != nil {
		http.Error(w, "OpenCCModels could not complete the connection to the selected provider.", http.StatusBadGateway)
		return
	}
	defer res.Body.Close()
	if res.StatusCode != http.StatusOK {
		// Avoid exposing upstream headers or error text, which may echo private input.
		status := http.StatusBadGateway
		if res.StatusCode == http.StatusBadRequest || res.StatusCode == http.StatusUnprocessableEntity {
			status = res.StatusCode
			w.Header().Set("X-Should-Retry", "false")
		}
		http.Error(w, fmt.Sprintf("OpenCCModels received HTTP %d from the selected provider.", res.StatusCode), status)
		return
	}
	typ := strings.Split(res.Header.Get("Content-Type"), ";")[0]
	if typ != "text/event-stream" && typ != "application/json" {
		http.Error(w, "OpenCCModels received an unexpected response format from the selected provider.", http.StatusBadGateway)
		return
	}
	w.Header().Set("Content-Type", typ)
	buf := make([]byte, 8192)
	var tail []byte
	var meter streamMeter
	measure := !count && !migrating && typ == "text/event-stream"
	for {
		n, err := res.Body.Read(buf)
		if n > 0 {
			now := time.Now()
			if _, e := w.Write(buf[:n]); e != nil {
				return
			}
			w.(http.Flusher).Flush()
			if measure {
				meter.read(buf[:n], now)
			}
			if migrating {
				tail = append(tail, buf[:n]...)
				if len(tail) > 1024 {
					tail = tail[len(tail)-1024:]
				}
			}
		}
		if err == io.EOF {
			break
		}
		if err != nil {
			panic(http.ErrAbortHandler)
		}
	}
	if measure && r.Context().Err() == nil {
		sample = meter.result()
	}
	if migrating && bytes.Contains(tail, []byte("\nevent: message_stop\n")) {
		s.mu.Lock()
		defer s.mu.Unlock()
		if s.Frozen {
			v := s.Sessions[session]
			v.NativeTurn = true
			s.Sessions[session] = v
			s.grant = ""
			if !s.save() {
				v.NativeTurn = false
				s.Sessions[session] = v
			}
		}
	}
}
