// Loopback fixture only. All credentials, hosts and model IDs are synthetic.
package main

import (
	"bytes"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"time"
)

func read(name string) []byte {
	b, err := os.ReadFile(name)
	if err != nil || len(b) == 0 {
		panic("lab file unavailable")
	}
	return b
}

func main() {
	ca := x509.NewCertPool()
	if !ca.AppendCertsFromPEM(read("client.crt")) {
		panic("bad lab trust")
	}
	keys := []string{"", string(read("private/ci")), string(read("private/cc"))}
	upstream := http.Client{
		Timeout:       15 * time.Second,
		Transport:     &http.Transport{MaxIdleConnsPerHost: 16, IdleConnTimeout: 30 * time.Second, DisableCompression: true},
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse },
	}
	handler := func(w http.ResponseWriter, r *http.Request) {
		if r.Method != "POST" || r.URL.Path != "/v1/messages" || r.Header.Get("Content-Encoding") != "" {
			w.WriteHeader(404)
			return
		}
		input, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 1<<20))
		var body map[string]json.RawMessage
		var model string
		if err != nil || json.Unmarshal(input, &body) != nil || json.Unmarshal(body["model"], &model) != nil {
			w.WriteHeader(400)
			return
		}
		slot, ok := map[string]int{"claude-sonnet-4-6": 0, "occ/ci/shared": 1, "occ/cc/shared": 2}[model]
		if !ok {
			w.WriteHeader(403)
			return
		}
		if slot != 0 {
			body["model"] = json.RawMessage(`"shared"`)
		}
		data, err := json.Marshal(body)
		if err != nil {
			w.WriteHeader(400)
			return
		}
		target := fmt.Sprintf("http://127.0.0.1:%d/v1/messages", 19000+slot)
		req, err := http.NewRequestWithContext(r.Context(), "POST", target, bytes.NewReader(data))
		if err != nil {
			w.WriteHeader(500)
			return
		}
		req.Header.Set("Content-Type", "application/json")
		req.Header.Set("Anthropic-Version", "2023-06-01")
		switch slot {
		case 0:
			if r.Header.Get("X-Api-Key") != "mock-native" {
				w.WriteHeader(401)
				return
			}
			req.Header.Set("X-Api-Key", r.Header.Get("X-Api-Key"))
		case 1:
			req.Header.Set("X-Api-Key", keys[1])
		case 2:
			req.Header.Set("Authorization", "Bearer "+keys[2])
			// This lab uses a single synthetic conversation.
			req.Header.Set("CommandCode-Session-Id", "mock-conversation")
		}
		res, err := upstream.Do(req)
		if err != nil {
			w.WriteHeader(502)
			return
		}
		defer res.Body.Close()
		if res.StatusCode != 200 || res.Header.Get("Content-Type") != "text/event-stream" {
			w.WriteHeader(502)
			return
		}
		w.Header().Set("Content-Type", "text/event-stream")
		buf := make([]byte, 8192)
		for {
			n, err := res.Body.Read(buf)
			if n > 0 {
				if _, e := w.Write(buf[:n]); e != nil {
					return
				}
				w.(http.Flusher).Flush()
			}
			if err == io.EOF {
				return
			}
			if err != nil {
				panic(http.ErrAbortHandler)
			}
		}
	}
	server := http.Server{Addr: "127.0.0.1:19003", Handler: http.HandlerFunc(handler),
		TLSConfig: &tls.Config{MinVersion: tls.VersionTLS12, ClientAuth: tls.RequireAndVerifyClientCert, ClientCAs: ca},
		ErrorLog:  log.New(io.Discard, "", 0), ReadTimeout: 10 * time.Second, WriteTimeout: 20 * time.Second, IdleTimeout: 30 * time.Second}
	if server.ListenAndServeTLS("service.crt", "service.key") != nil {
		os.Exit(1)
	}
}
