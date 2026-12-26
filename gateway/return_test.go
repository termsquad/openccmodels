package main

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestClaudeReturn(t *testing.T) {
	g := newGateway(t.TempDir())
	g.Providers[1].Models = []string{"shared"}
	register(t, g, "s", nativeID)
	for _, change := range [][2]string{{nativeID, cheaperID}, {cheaperID, nativeID}} {
		for _, op := range []string{"prepare", "selection"} {
			if switchEvent(g, op, "picker", change[0], change[1]) != 200 {
				t.Fatal("picker change")
			}
		}
	}
	hits, status := 0, 200
	var history string
	g.client.Transport = captureTransport(func(req *http.Request) (*http.Response, error) {
		hits++
		if req.URL.Host != "api.anthropic.com" {
			t.Fatal("fallback")
		}
		var body struct{ Messages json.RawMessage }
		if json.NewDecoder(req.Body).Decode(&body) != nil || string(body.Messages) != history {
			t.Fatal("history changed")
		}
		res := &http.Response{StatusCode: status, Header: http.Header{"Content-Type": {"application/json"}, "X-Private": {"fixture-secret"}}}
		if status == 200 {
			res.Body = io.NopCloser(strings.NewReader("{}"))
		} else {
			res.Body = io.NopCloser(strings.NewReader(`{"error":{"message":"private-history fixture-secret"}}`))
		}
		return res, nil
	})
	call := func(block, path string) *httptest.ResponseRecorder {
		history = fmt.Sprintf(`[{"role":"user","content":"test"},{"role":"assistant","content":[%s,{"type":"text","text":"private-history"}]},{"role":"user","content":"next"}]`, block)
		r := httptest.NewRequest("POST", "/v1/messages"+path, strings.NewReader(`{"model":"`+nativeID+`","messages":`+history+`}`))
		r.Header.Set("X-Claude-Code-Session-Id", "s")
		r.Header.Set("Authorization", "Bearer fixture-secret")
		r.Header.Set("Anthropic-Version", "2023-06-01")
		r.Header.Set("Anthropic-Beta", "oauth-test")
		w := httptest.NewRecorder()
		g.messages(w, r)
		for _, private := range []string{"private-history", "fixture-secret"} {
			if strings.Contains(w.Body.String()+fmt.Sprint(w.Header()), private) {
				t.Fatal("unsafe error")
			}
		}
		return w
	}
	const signed = `{"type":"thinking","thinking":"","signature":"fixture-signature"},{"type":"redacted_thinking","data":"opaque"}`
	if call(signed, "").Code != 200 {
		t.Fatal("signed history blocked")
	}
	t.Run("no retryable gateway error for a bad request", func(t *testing.T) {
		status = 400
		before := hits
		w := call(signed, "")
		if w.Code != 400 || hits != before+1 || !strings.Contains(w.Body.String(), "HTTP 400") {
			t.Fatalf("status=%d", w.Code)
		}
	})
	raw, err := os.ReadFile(filepath.Join(g.dir, "state.json"))
	if err != nil || strings.Contains(string(raw), "private-history") || strings.Contains(string(raw), "fixture-signature") {
		t.Fatal("unsafe registry")
	}
}

func TestUnsignedThinkingVariants(t *testing.T) {
	const visible = `{"type":"text","text":"keep"}`
	for _, signature := range []string{"", `,"signature":""`, `,"signature":null`, `,"signature":"  "`} {
		input := `[{"role":"assistant","content":[{"type":"thinking","thinking":"private"` + signature + `},{"type":"text","text":"keep"}]},{"role":"user","content":"next"}]`
		got, reason := claudeHistory(json.RawMessage(input))
		if reason != "" || strings.Contains(string(got), "thinking") || !strings.Contains(string(got), visible) || !strings.Contains(string(got), "next") {
			t.Fatal("unexpected history after returning to Claude")
		}
	}
}

func TestAutomaticReturn(t *testing.T) {
	g := newGateway(t.TempDir())
	g.Sessions["s"] = record{Model: nativeID, Revision: 3}
	const unsigned = `{"type":"thinking","thinking":"private"}`
	const signed = `{"type":"thinking","thinking":"keep","signature":"fixture"}`
	const redacted = `{"type":"redacted_thinking","data":"opaque"}`
	const visible = `{"type":"text","text":"answer"}`
	const use = `{"type":"tool_use","id":"abc","name":"read","input":{}}`
	const result = `{"role":"user","content":[{"type":"tool_result","tool_use_id":"abc","content":"ok"}]}`
	const next = `{"role":"user","content":[{"type":"text","text":"next"}]}`
	const old = `{"role":"assistant","content":[` + signed + `,` + unsigned + `,` + redacted + `,` + visible + `,` + use + `]}`
	hits := 0
	g.client.Transport = captureTransport(func(req *http.Request) (*http.Response, error) {
		hits++
		data, err := io.ReadAll(req.Body)
		if err != nil || req.URL.Host != "api.anthropic.com" || strings.Contains(string(data), "private") {
			t.Fatal("unsafe request")
		}
		for _, item := range []string{signed, redacted, visible, use, result, next} {
			if !strings.Contains(string(data), item) {
				t.Fatal("missing content")
			}
		}
		return &http.Response{StatusCode: 200, Header: http.Header{"Content-Type": {"application/json"}}, Body: io.NopCloser(strings.NewReader("{}"))}, nil
	})
	call := func(messages, path string) int {
		r := httptest.NewRequest("POST", "/v1/messages"+path, strings.NewReader(`{"model":"`+nativeID+`","messages":[`+messages+`]}`))
		r.Header.Set("X-Claude-Code-Session-Id", "s")
		r.Header.Set("Authorization", "Bearer fixture")
		r.Header.Set("Anthropic-Version", "2023-06-01")
		r.Header.Set("Anthropic-Beta", "oauth-test")
		w := httptest.NewRecorder()
		g.messages(w, r)
		return w.Code
	}
	for _, path := range []string{"", "/count_tokens"} {
		if code := call(old+","+result+`,{"role":"assistant","content":"done"},`+next, path); code != 200 {
			t.Fatalf("return rejected: %d", code)
		}
	}
	if hits != 2 {
		t.Fatal("missing dispatch")
	}
	if call(old+","+result, "") != 400 || call(`{"role":"assistant","content":[`+unsigned+`]},`+next, "") != 400 || hits != 2 {
		t.Fatal("modified an unfinished tool turn or emptied a message")
	}
}
