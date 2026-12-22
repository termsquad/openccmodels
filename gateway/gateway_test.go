package main

import (
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"
)

func TestRoutes(t *testing.T) {
	for _, test := range []struct {
		id   string
		slot int
		name string
	}{
		{"occ/ci/shared", 1, "shared"}, {"occ/cc/shared", 2, "shared"}, {"claude-sonnet-4-6", 0, "claude-sonnet-4-6"}, {"occ/x/shared", -1, ""}, {"occ/ci/other", -1, ""}, {"claude-unknown", -1, ""}} {
		s := newGateway(t.TempDir())
		s.Providers[1].Models = []string{"shared"}
		s.Providers[2].Models = []string{"shared"}
		n, m := s.route(test.id)
		if n != test.slot || m != test.name {
			t.Fatal(test.id, n, m)
		}
	}
}
func TestCache(t *testing.T) {
	s := newGateway(t.TempDir())
	hits := 0
	h := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		hits++
		if r.Header.Get("X-Api-Key") != "fixture" {
			t.Error("wrong credential")
		}
		fmt.Fprint(w, `{"data":[{"id":"shared","supported_endpoints":["/v1/messages"],"type":"text","features":["tool-use"]},{"id":"chat-only"},{"id":"unsafe@bad","type":"text","features":["tool-use"],"supported_endpoints":["/v1/messages"]}]}`)
	}))
	defer h.Close()
	s.origins[1] = h.URL
	s.keys[1] = "fixture"
	var wg sync.WaitGroup
	for i := 0; i < 6; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if !s.refresh(1, false) {
				t.Error("refresh")
			}
		}()
	}
	wg.Wait()
	if hits != 1 || len(s.Providers[1].Models) != 1 {
		t.Fatal(hits, s.Providers[1])
	}
	s.Providers[1].Updated = time.Now().Add(-24 * time.Hour)
	if !s.refresh(1, false) || !s.refresh(1, true) || hits != 3 {
		t.Fatal("expiry or manual refresh")
	}
	h.Close()
	if s.refresh(1, true) || len(s.Providers[1].Models) != 1 {
		t.Fatal("cache loss")
	}
}
func TestBoundary(t *testing.T) {
	s := newGateway(t.TempDir())
	hits := 0
	h := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		hits++
		if r.Header.Get("Authorization") != "Bearer fixture" || r.Header.Get("X-Api-Key") != "" || r.Header.Get("CommandCode-Session-Id") != "test-session" {
			t.Error("credential boundary")
		}
		b, _ := io.ReadAll(r.Body)
		if strings.Contains(string(b), "occ/") {
			t.Error("ID not translated")
		}
		http.Redirect(w, r, "/other", 307)
	}))
	defer h.Close()
	s.origins[2] = h.URL
	s.Providers[2].Models = []string{"shared"}
	register(t, s, "test-session", commandID)
	call := func() {
		r := httptest.NewRequest("POST", "/v1/messages", strings.NewReader(`{"model":"occ/cc/shared"}`))
		r.Header.Set("X-Claude-Code-Session-Id", "test-session")
		r.Header.Set("X-Api-Key", "mock-native")
		w := httptest.NewRecorder()
		s.messages(w, r)
		if w.Code < 400 || strings.Contains(w.Body.String(), "fixture") {
			t.Fatal("unsafe response")
		}
	}
	call()
	if hits != 0 {
		t.Fatal("missing key")
	}
	s.keys[2] = "fixture"
	call()
	if hits != 1 {
		t.Fatal("redirect", hits)
	}
	s.Frozen = true
	call()
	if hits != 1 {
		t.Fatal("retirement")
	}
}

func TestRemovalRequiresIndependentVerification(t *testing.T) {
	g := newGateway(t.TempDir())
	g.Frozen = true
	g.Sessions["s"] = record{Model: "occ/ci/shared", NativeTurn: true}
	call := func(op string) int {
		req := httptest.NewRequest("POST", "/control", strings.NewReader(fmt.Sprintf(`{"Op":"%s","Session":"s"}`, op)))
		w := httptest.NewRecorder()
		g.control(w, req)
		return w.Code
	}
	if call("purge") != 409 || call("verify") != 200 || call("purge") != 200 {
		t.Fatal("unverified retirement")
	}
}
func TestAutomaticRetryBackoff(t *testing.T) {
	hits := 0
	h := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { hits++; w.WriteHeader(503) }))
	defer h.Close()
	g := newGateway(t.TempDir())
	g.keys[1] = "fixture"
	g.origins[1] = h.URL
	if g.refresh(1, false) || g.refresh(1, false) || hits != 1 {
		t.Fatal("automatic retry")
	}
	if g.refresh(1, true) || hits != 2 {
		t.Fatal("manual refresh")
	}
}
