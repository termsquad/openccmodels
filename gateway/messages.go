package main

import (
	"bytes"
	"compress/gzip"
	"encoding/json"
	"io"
	"net/http"
	"strings"
)

func reject(w http.ResponseWriter, status int) {
	http.Error(w, "OpenCCModels blocked this request", status)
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
	s.active++
	s.mu.Unlock()
	defer func() { s.mu.Lock(); s.active--; s.mu.Unlock() }()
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
		// Only fixed synthetic identities are accepted by the experimental build.
		switch {
		case r.Header.Get("X-Api-Key") == "mock-native":
			req.Header.Set("X-Api-Key", "mock-native")
		case r.Header.Get("Authorization") == "Bearer mock-native":
			req.Header.Set("Authorization", "Bearer mock-native")
			req.Header.Set("Anthropic-Beta", r.Header.Get("Anthropic-Beta"))
		default:
			reject(w, 401)
			return
		}
	} else {
		auth(req, slot, key)
		if slot == 2 {
			req.Header.Set("CommandCode-Session-Id", session)
		}
	}
	res, err := s.client.Do(req)
	if err != nil {
		reject(w, 502)
		return
	}
	defer res.Body.Close()
	typ := strings.Split(res.Header.Get("Content-Type"), ";")[0]
	if res.StatusCode != 200 || (typ != "text/event-stream" && typ != "application/json") {
		reject(w, 502)
		return
	}
	w.Header().Set("Content-Type", typ)
	buf := make([]byte, 8192)
	var tail []byte
	for {
		n, err := res.Body.Read(buf)
		if n > 0 {
			if _, e := w.Write(buf[:n]); e != nil {
				return
			}
			w.(http.Flusher).Flush()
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
