package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

const nativeID = "claude-sonnet-4-6"
const cheaperID = "occ/ci/shared"
const commandID = "occ/cc/shared"

func sessionFixture(t *testing.T) (*gateway, *int) {
	g := newGateway(t.TempDir())
	hits := 0
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		hits++
		w.Header().Set("Content-Type", "application/json")
		w.Write([]byte("{}"))
	}))
	t.Cleanup(server.Close)
	for i := range g.origins {
		g.origins[i] = server.URL
		g.Providers[i].Models = []string{"shared"}
		g.keys[i] = "fixture"
	}
	return g, &hits
}
func send(g *gateway, session, model, path string) int {
	r := httptest.NewRequest("POST", "/v1/messages"+path, strings.NewReader(`{"model":"`+model+`"}`))
	r.Header.Set("X-Claude-Code-Session-Id", session)
	r.Header.Set("X-Api-Key", "mock-native")
	w := httptest.NewRecorder()
	g.messages(w, r)
	return w.Code
}
func switchEvent(g *gateway, op, source, from, to string) int {
	b, _ := json.Marshal(map[string]string{"Op": op, "Source": source, "Session": "s", "From": from, "Model": to, "Requested": to})
	r := httptest.NewRequest("POST", "/control", strings.NewReader(string(b)))
	w := httptest.NewRecorder()
	g.control(w, r)
	return w.Code
}
func register(t *testing.T, g *gateway, id, model string) {
	t.Helper()
	b, _ := json.Marshal(action{Op: "start", Source: "startup", Session: id, Model: model})
	w := httptest.NewRecorder()
	g.control(w, httptest.NewRequest("POST", "/control", strings.NewReader(string(b))))
	if w.Code != 200 {
		t.Fatal("registration failed", w.Code)
	}
}
func TestSessionBoundary(t *testing.T) {
	for _, first := range []string{nativeID, cheaperID, commandID} {
		g, hits := sessionFixture(t)
		register(t, g, "s", first)
		register(t, g, "independent", cheaperID)
		if send(g, "s", first, "") != 200 {
			t.Fatal("initial")
		}
		for _, other := range []string{nativeID, cheaperID, commandID} {
			if other == first {
				continue
			}
			for _, path := range []string{"", "/count_tokens"} {
				if send(g, "s", other, path) != 403 || *hits != 1 {
					t.Fatal("provider changed", first, other)
				}
			}
		}
		if send(g, "s", first, "") != 200 || send(g, "independent", cheaperID, "") != 200 {
			t.Fatal("unrelated request blocked")
		}
	}
}
func TestExplicitSwitch(t *testing.T) {
	g, hits := sessionFixture(t)
	register(t, g, "s", cheaperID)
	send(g, "s", cheaperID, "")
	for _, source := range []string{"auto", "resume", "sdk", "command", "unknown", ""} {
		switchEvent(g, "prepare", source, cheaperID, commandID)
		switchEvent(g, "selection", source, cheaperID, commandID)
		if send(g, "s", commandID, "") != 403 {
			t.Fatal("unverified", source)
		}
	}
	sw := func(op, from, to string) int { return switchEvent(g, op, "picker", from, to) }
	if sw("selection", cheaperID, commandID) == 200 || sw("prepare", nativeID, commandID) == 200 {
		t.Fatal("stale")
	}
	if sw("prepare", cheaperID, commandID) != 200 || send(g, "s", commandID, "") != 403 || sw("selection", cheaperID, nativeID) == 200 || sw("selection", cheaperID, commandID) == 200 {
		t.Fatal("mismatch")
	}
	if sw("prepare", cheaperID, commandID) != 200 || sw("selection", cheaperID, commandID) != 200 || sw("selection", cheaperID, commandID) == 200 {
		t.Fatal("once only")
	}
	if send(g, "s", cheaperID, "") != 403 || send(g, "s", commandID, "") != 200 || *hits != 2 {
		t.Fatal("new binding")
	}
	raw, err := os.ReadFile(filepath.Join(g.dir, "state.json"))
	if err != nil {
		t.Fatal(err)
	}
	restarted := newGateway(g.dir)
	if json.Unmarshal(raw, &restarted.state) != nil || send(restarted, "s", nativeID, "") != 403 {
		t.Fatal("lost on restart")
	}
	if sw("prepare", commandID, nativeID) != 200 {
		t.Fatal("prepare")
	}
	p := g.pending["s"]
	p.until = time.Now().Add(-time.Second)
	g.pending["s"] = p
	if sw("selection", commandID, nativeID) == 200 || send(g, "s", nativeID, "") != 403 {
		t.Fatal("expired")
	}
	if sw("prepare", commandID, nativeID) != 200 || sw("selection", commandID, nativeID) != 200 || g.Sessions["s"].NativeOnly {
		t.Fatal("lost prior external use")
	}
}

func TestUnknownSession(t *testing.T) {
	g, hits := sessionFixture(t)
	for _, model := range []string{nativeID, cheaperID, commandID} {
		for _, suffix := range []string{"", "/count_tokens"} {
			if send(g, "s", model, suffix) != 403 || *hits != 0 {
				t.Fatal("unregistered session reached an upstream", model, suffix, *hits)
			}
		}
	}
	for _, source := range []string{"fork", "resume", "compact", "clear", "", "unknown"} {
		if switchEvent(g, "start", source, "", cheaperID) == 200 {
			t.Fatal("unexpected admission", source)
		}
	}
	for _, op := range []string{"prepare", "selection"} {
		if switchEvent(g, op, "picker", nativeID, cheaperID) == 200 {
			t.Fatal("switch created a session", op)
		}
	}
	if len(g.Sessions) != 0 || *hits != 0 {
		t.Fatal("session created")
	}
	g.Sessions["s"] = record{}
	if send(g, "s", nativeID, "") != 403 || *hits != 0 {
		t.Fatal("incomplete record treated as startup")
	}
}

func TestStartup(t *testing.T) {
	g, hits := sessionFixture(t)
	start := func(model string) int { return switchEvent(g, "start", "startup", "", model) }
	if start("bogus") == 200 || start(cheaperID) != 200 || start(nativeID) == 200 || send(g, "s", nativeID, "") != 403 || *hits != 0 {
		t.Fatal("invalid startup or provider")
	}
	if send(g, "s", cheaperID, "") != 200 || start(commandID) == 200 || send(g, "s", commandID, "") != 403 || *hits != 1 {
		t.Fatal("binding replaced")
	}
	register(t, g, "headless", "")
	if send(g, "headless", commandID, "") != 200 || send(g, "headless", nativeID, "") != 403 || *hits != 2 {
		t.Fatal("headless startup")
	}
	register(t, g, "expired", cheaperID)
	g.fresh["expired"] = startup{cheaperID, time.Now().Add(-time.Second)}
	if send(g, "expired", cheaperID, "") != 403 || *hits != 2 {
		t.Fatal("expired startup")
	}
}
