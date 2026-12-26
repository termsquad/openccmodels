package main

import (
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestCheaperInferenceContract(t *testing.T) {
	g := newGateway(t.TempDir())
	g.keys[1] = "fixture-ci"
	hits := 0
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("X-Api-Key") != "fixture-ci" || r.Header.Get("Authorization") != "" || r.Header.Get("Anthropic-Beta") != "" || r.Header.Get("Cookie") != "" {
			t.Error("credential or capability crossed provider boundary")
		}
		if r.Method == "GET" {
			if r.URL.RequestURI() != "/v1/models?type=text&streaming=true" {
				t.Error("missing text and streaming filters")
			}
			fmt.Fprint(w, `{"data":[
        {"id":"vendor/model","type":"text","supported_endpoints":["/v1/messages"],"features":["reasoning","tool-use"]},
        {"id":"vendor/coder","type":"text","supported_endpoints":["/v1/messages"],"features":["tool-use"]},
        {"id":"vendor/model","type":"text","supported_endpoints":["/v1/messages"],"features":["tool-use"]},
        {"id":"vendor/plain","type":"text","supported_endpoints":["/v1/messages"],"features":[]},
        {"id":"vendor/wrong","type":"text","supported_endpoints":["/v1/chat/completions"],"features":["tool-use"]},
        {"id":"vendor/other","type":"image","supported_endpoints":["/v1/messages"],"features":["tool-use"]},
        {"id":"vendor/mock","tools":true,"supported_endpoints":["/v1/messages"]}]}`)
			return
		}
		hits++
		if r.URL.RequestURI() != "/v1/messages" || r.Header.Get("X-CI-Model-Lock") != "1" {
			t.Error("model substitution not disabled")
		}
		w.Header().Set("Content-Type", "application/json")
		fmt.Fprint(w, `{}`)
	}))
	defer server.Close()
	g.origins[1] = server.URL
	if !g.refresh(1, true) || strings.Join(g.Providers[1].Models, ",") != "vendor/model,vendor/coder" {
		t.Fatal("unexpected catalog")
	}
	const model = "occ/ci/vendor/model"
	register(t, g, "a", model)
	r := httptest.NewRequest("POST", "/v1/messages?beta=true", strings.NewReader(`{"model":"occ/ci/vendor/model"}`))
	r.Header.Set("X-Claude-Code-Session-Id", "a")
	r.Header.Set("Authorization", "Bearer fixture-only")
	r.Header.Set("Anthropic-Beta", "oauth-test")
	r.Header.Set("Cookie", "fixture")
	w := httptest.NewRecorder()
	g.messages(w, r)
	if w.Code != 200 || hits != 1 {
		t.Fatal("wrong delivery")
	}
}

// No DNS, sockets or actual credentials. Inspect the final request that
// would leave the gateway for Anthropic, including the token-count path.
type captureTransport func(*http.Request) (*http.Response, error)

func (fn captureTransport) RoundTrip(req *http.Request) (*http.Response, error) { return fn(req) }

func TestSubscriptionRequest(t *testing.T) {
	g := newGateway(t.TempDir())
	register(t, g, "a", nativeID)
	const marker = "Bearer fixture-only"
	const capabilities = "test-feature,oauth-fixture,other"
	hits := 0
	g.client.Transport = captureTransport(func(req *http.Request) (*http.Response, error) {
		hits++
		if req.URL.Scheme != "https" || req.URL.Host != "api.anthropic.com" || req.URL.RawQuery != "beta=true" ||
			req.Header.Get("Authorization") != marker || req.Header.Get("Anthropic-Version") != "2023-06-01" ||
			req.Header.Get("Anthropic-Beta") != capabilities || req.Header.Get("X-Api-Key") != "" ||
			req.Header.Get("Cookie") != "" || req.Header.Get("X-CI-Model-Lock") != "" {
			t.Fatal("header or origin mismatch")
		}
		return &http.Response{StatusCode: 200, Header: http.Header{"Content-Type": {"application/json"}}, Body: io.NopCloser(strings.NewReader("{}"))}, nil
	})
	call := func(path string, mutate func(http.Header)) int {
		r := httptest.NewRequest("POST", "/v1/messages"+path+"?beta=true", strings.NewReader(`{"model":"claude-sonnet-4-6"}`))
		r.Header.Set("X-Claude-Code-Session-Id", "a")
		r.Header.Set("Authorization", marker)
		r.Header.Set("Anthropic-Version", "2023-06-01")
		r.Header.Set("Anthropic-Beta", capabilities)
		r.Header.Set("Cookie", "fixture")
		if mutate != nil {
			mutate(r.Header)
		}
		w := httptest.NewRecorder()
		g.messages(w, r)
		if strings.Contains(w.Body.String(), marker) {
			t.Fatal("identity reflected")
		}
		return w.Code
	}
	for _, mutate := range []func(http.Header){
		func(h http.Header) { h.Del("Authorization") },
		func(h http.Header) { h.Add("Authorization", marker) },
		func(h http.Header) { h.Set("X-Api-Key", "fixture") },
		func(h http.Header) { h.Del("Anthropic-Beta") },
		func(h http.Header) { h.Set("Anthropic-Beta", "test-feature") },
		func(h http.Header) { h.Del("Anthropic-Version") },
	} {
		if call("", mutate) < 400 || hits != 0 {
			t.Fatal("invalid subscription request reached upstream")
		}
	}
	for _, path := range []string{"", "/count_tokens"} {
		if call(path, nil) != 200 {
			t.Fatal("valid synthetic request refused")
		}
	}
	g.origins[0] = "https://api.anthropic.com.invalid"
	if call("", nil) < 400 || hits != 2 {
		t.Fatal("wrong origin")
	}
	raw, err := os.ReadFile(filepath.Join(g.dir, "state.json"))
	if err != nil || strings.Contains(string(raw), marker) {
		t.Fatal("registry check failed")
	}
}
