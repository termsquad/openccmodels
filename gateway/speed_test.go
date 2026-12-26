package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestSpeedWindow(t *testing.T) {
	// Split fields across reads and separate client-side tool work from the stream.
	start := time.Now()
	var m streamMeter
	m.read([]byte("event: message_sta"), start)
	m.read([]byte("rt\r\ndata: {}\r\n\r\nevent: content_block_delta\ndata: {}\n\n"), start)
	m.read([]byte("event: content_block_delta\ndata: {}\n\nevent: message_delta\ndata: {\"usage\":{\"output_to"), start.Add(time.Second))
	m.read([]byte("kens\":42}}\n\n"), start.Add(time.Second))
	if m.result().TPS != 0 {
		t.Fatal("unfinished sample")
	}
	m.read([]byte("event: message_stop\ndata: {}\n\n"), start.Add(5*time.Second))
	if got := m.result(); got.TPS != 42 || got.Tokens != 42 {
		t.Fatal(got)
	}
}

func TestUnavailableSpeed(t *testing.T) {
	start := time.Now()
	for _, tc := range []struct {
		seconds time.Duration
		ending  string
	}{
		{time.Millisecond, ""}, {time.Second, "event: error\ndata: {}\n\n"},
		{time.Second, "event: message_delta\ndata: {}\n\n"},
		{time.Second, "event: message_delta\ndata: invalid\n\n"},
		{time.Second, "event: message_delta\ndata: {\"usage\":{\"output_tokens\":-2}}\n\n"},
		{time.Second, strings.Repeat("x", 9000) + "\n\n"},
	} {
		var m streamMeter
		m.read([]byte("event: message_start\ndata: {}\n\nevent: content_block_delta\ndata: {}\n\n"), start)
		m.read([]byte("event: content_block_delta\ndata: {}\n\nevent: message_delta\ndata: {\"usage\":{\"output_tokens\":42}}\n\n"+tc.ending+"event: message_stop\ndata: {}\n\n"), start.Add(tc.seconds))
		if m.result().TPS != 0 {
			t.Fatal("unreliable speed")
		}
	}
}

func TestSpeedScope(t *testing.T) {
	g, _ := sessionFixture(t)
	g.Sessions["s"] = record{Model: cheaperID, Revision: 1, last: speed{Tokens: 10, TPS: 50}}
	read := func(session, model string) float64 {
		raw, _ := json.Marshal(action{Op: "speed", Session: session, Model: model})
		w := httptest.NewRecorder()
		g.control(w, httptest.NewRequest("POST", "/control", strings.NewReader(string(raw))))
		var v speed
		if w.Code != 200 || json.Unmarshal(w.Body.Bytes(), &v) != nil || strings.Contains(w.Body.String(), "Sessions") {
			t.Fatal("bad response")
		}
		return v.TPS
	}
	if read("s", cheaperID) != 50 || read("other", cheaperID) != 0 || read("s", nativeID) != 0 {
		t.Fatal("speed crossed sessions or models")
	}
	b, _ := json.Marshal(g.state)
	if strings.Contains(string(b), "TPS") {
		t.Fatal("persistent sample")
	}
	// Reading the last completed measurement during a second request must work.
	g.client.Transport = captureTransport(func(req *http.Request) (*http.Response, error) {
		if read("s", cheaperID) != 50 {
			t.Fatal("overlap erased the completed sample")
		}
		return &http.Response{StatusCode: 200, Header: http.Header{"Content-Type": {"application/json"}}, Body: http.NoBody}, nil
	})
	if send(g, "s", cheaperID, "") != 200 || read("s", cheaperID) != 0 {
		t.Fatal("old sample after non-stream response")
	}
}
