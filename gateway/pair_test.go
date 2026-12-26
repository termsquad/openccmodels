package main

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

// Use the HTTPS routing code, but replace the transport before the first request.
func TestPrivatePair(t *testing.T) {
	g := newGateway(t.TempDir())
	g.restrictPair()
	if g.origins[2] != "" {
		t.Fatal("third origin enabled")
	}
	g.Providers[2].Models = []string{"shared"}
	if slot, _ := g.route(commandID); slot >= 0 {
		t.Fatal("stale third route")
	}
	g.client.Transport = captureTransport(func(*http.Request) (*http.Response, error) { t.Fatal("unexpected network request"); return nil, nil })
	for _, a := range []action{{Op: "connect", Slot: 2, Key: "mock"}, {Op: "connect", Slot: 1, Key: "mock", Keyring: true}} {
		raw, _ := json.Marshal(a)
		w := httptest.NewRecorder()
		g.control(w, httptest.NewRequest("POST", "/control", strings.NewReader(string(raw))))
		if w.Code < 400 {
			t.Fatal("unsupported credential path")
		}
	}
	const bearer = "Bearer synthetic-only"
	const ci = "ci-synthetic"
	g.keys[1] = ci
	var seen []string
	g.client.Transport = captureTransport(func(req *http.Request) (*http.Response, error) {
		if req.URL.Scheme != "https" || req.URL.User != nil || req.Header.Get("Cookie") != "" {
			t.Fatal("unexpected transport")
		}
		body := "{}"
		switch req.URL.Host {
		case "api.anthropic.com":
			if req.Header.Get("Authorization") != bearer || req.Header.Get("X-Api-Key") != "" || req.Header.Get("Anthropic-Beta") != "oauth-test" {
				t.Fatal("wrong native auth")
			}
		case "api.cheaperinference.com":
			if req.Header.Get("X-Api-Key") != ci || req.Header.Get("Authorization") != "" || req.Header.Get("Anthropic-Beta") != "" {
				t.Fatal("wrong external auth")
			}
			if req.Method == "GET" {
				if req.URL.RequestURI() != "/v1/models?type=text&streaming=true" {
					t.Fatal("catalog URL")
				}
				body = `{"data":[{"id":"shared","type":"text","supported_endpoints":["/v1/messages"],"features":["tool-use"]}]}`
			}
		default:
			t.Fatal("unexpected host")
		}
		if req.Method == "POST" {
			var payload struct{ Model string }
			if json.NewDecoder(req.Body).Decode(&payload) != nil || req.URL.Path != "/v1/messages" {
				t.Fatal("invalid outgoing request")
			}
			if req.URL.Host == "api.cheaperinference.com" && req.Header.Get("X-CI-Model-Lock") != "1" {
				t.Fatal("unlocked")
			}
			seen = append(seen, req.URL.Host+"/"+payload.Model)
		}
		return &http.Response{StatusCode: 200, Header: http.Header{"Content-Type": {"application/json"}}, Body: io.NopCloser(strings.NewReader(body))}, nil
	})
	if !g.refresh(1, true) {
		t.Fatal("catalog")
	}
	register(t, g, "s", nativeID)
	turn := func(id string) int {
		req := httptest.NewRequest("POST", "/v1/messages", strings.NewReader(fmt.Sprintf(`{"model":%q}`, id)))
		req.Header.Set("X-Claude-Code-Session-Id", "s")
		req.Header.Set("Authorization", bearer)
		req.Header.Set("Anthropic-Beta", "oauth-test")
		req.Header.Set("Anthropic-Version", "2023-06-01")
		req.Header.Set("Cookie", "ignore")
		w := httptest.NewRecorder()
		g.messages(w, req)
		return w.Code
	}
	if turn(nativeID) != 200 || turn(cheaperID) != 403 {
		t.Fatal("initial provider binding")
	}
	from := nativeID
	for _, to := range []string{cheaperID, nativeID} {
		for _, op := range []string{"prepare", "selection"} {
			if switchEvent(g, op, "picker", from, to) != 200 {
				t.Fatal("switch rejected")
			}
		}
		if turn(to) != 200 {
			t.Fatal("turn rejected")
		}
		from = to
	}
	if strings.Join(seen, ",") != "api.anthropic.com/"+nativeID+",api.cheaperinference.com/shared,api.anthropic.com/"+nativeID {
		t.Fatal("unexpected dispatch")
	}
}
