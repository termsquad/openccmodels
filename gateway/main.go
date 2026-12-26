package main

import (
	"bytes"
	"crypto/tls"
	"crypto/x509"
	"encoding/json"
	"encoding/pem"
	"io"
	"log"
	"net"
	"net/http"
	"os"
	"os/user"
	"regexp"
	"strings"

	"time"
)

// Empty builds stay disabled. Only the staged package binds to the OS account.
var pairHome string

func main() {
	if !platformReady() || len(os.Args) != 2 || os.Chdir(os.Args[1]) != nil {
		os.Exit(1)
	}
	g := newGateway(".")
	switch {
	case labBuild && pairHome == "":
		interfaces, err := net.Interfaces()
		if err != nil || len(interfaces) != 1 || interfaces[0].Name != "lo" {
			os.Exit(1)
		}
		g.origins = [3]string{"http://127.0.0.1:19000", "http://127.0.0.1:19001", "http://127.0.0.1:19002/provider"}
	case !labBuild && pairHome != "":
		cwd, err := os.Getwd()
		swap, e := os.ReadFile("/proc/swaps")
		home := pairHome
		if pairHome == "@account" {
			account, lookup := user.Current()
			if lookup != nil || !regexp.MustCompile("^/home/[a-zA-Z0-9._-]+$").MatchString(account.HomeDir) {
				os.Exit(1)
			}
			home = account.HomeDir
		} else if !regexp.MustCompile("^/tmp/occ[.][a-zA-Z0-9]+/home$").MatchString(home) {
			os.Exit(1)
		}
		if err != nil || e != nil || bytes.Count(swap, []byte("\n")) != 1 ||
			os.Getenv("HOME") != home || cwd != home+"/.local/share/openccmodels" {
			os.Exit(1)
		}
		g.restrictPair()
	default:
		os.Exit(1)
	}
	lock := protectProcess()
	defer lock.Close()
	raw, err := os.ReadFile("state.json")
	if err != nil || json.Unmarshal(raw, &g.state) != nil || g.Sessions == nil || (pairHome != "" && (g.Providers[1].Keyring || g.Providers[2].Keyring || len(g.Providers[2].Models) > 0)) {
		os.Exit(1)
	}
	pool := x509.NewCertPool()
	var pinned [2][]byte
	for i, file := range []string{"client.crt", "control.crt"} {
		data, err := os.ReadFile(file)
		block, _ := pem.Decode(data)
		if err != nil || block == nil || !pool.AppendCertsFromPEM(data) {
			os.Exit(1)
		}
		pinned[i] = block.Bytes
	}
	handler := func(w http.ResponseWriter, r *http.Request) {
		leaf := r.TLS.PeerCertificates[0].Raw
		if bytes.Equal(leaf, pinned[1]) {
			if r.Method != "POST" || r.URL.Path != "/control" {
				reject(w, 404)
				return
			}
			g.control(w, r)
			return
		}
		if !bytes.Equal(leaf, pinned[0]) {
			reject(w, 403)
			return
		}
		g.messages(w, r)
	}
	server := http.Server{Addr: "127.0.0.1:19003", Handler: http.HandlerFunc(handler), ReadTimeout: 15 * time.Second, IdleTimeout: 60 * time.Second,
		TLSConfig: &tls.Config{MinVersion: tls.VersionTLS13, ClientAuth: tls.RequireAndVerifyClientCert, ClientCAs: pool}, ErrorLog: log.New(io.Discard, "", 0)}
	if server.ListenAndServeTLS("service.crt", "service.key") != nil {
		os.Exit(1)
	}
}

type action struct {
	Op, Session, Model, Key string
	From, Requested, Source string
	Slot                    int
	Keyring                 bool
}

func (s *gateway) control(w http.ResponseWriter, r *http.Request) {
	var a action
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 8192)).Decode(&a) != nil {
		reject(w, 400)
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	i := a.Slot
	if i < 0 || i > 2 || ((labBuild || s.origins[2] == "") && a.Keyring) || s.origins[i] == "" {
		reject(w, 400)
		return
	}
	if s.Frozen && a.Op != "grant" && a.Op != "status" && a.Op != "freeze" && a.Op != "cancel" && a.Op != "revoke" && a.Op != "purge" && a.Op != "verify" {
		reject(w, 409)
		return
	}
	switch a.Op {
	case "speed":
		rec := s.Sessions[a.Session]
		if rec.Model == a.Model {
			json.NewEncoder(w).Encode(rec.last)
		} else {
			json.NewEncoder(w).Encode(speed{})
		}
		return
	case "status":
	case "start":
		if !s.start(a) {
			reject(w, 409)
			return
		}
	case "freeze", "cancel", "grant", "revoke":
		if s.active != 0 {
			reject(w, 409)
			return
		}
		s.grant = ""
		clear(s.pending)
		clear(s.fresh)
		if a.Op == "grant" {
			v, ok := s.Sessions[a.Session]
			if !s.Frozen || !ok || v.NativeOnly || !validSession.MatchString(a.Session) {
				reject(w, 409)
				return
			}
			v.Verified = false
			v.NativeTurn = false
			s.Sessions[a.Session] = v
			s.grant = a.Session
		} else if a.Op == "freeze" || a.Op == "cancel" {
			s.Frozen = a.Op == "freeze"
		}
	case "verify":
		rec, ok := s.Sessions[a.Session]
		if !s.Frozen || !ok || !rec.NativeTurn || s.active != 0 || s.grant != "" {
			reject(w, 409)
			return
		}
		rec.Verified = true
		s.Sessions[a.Session] = rec
	case "purge":
		for _, rec := range s.Sessions {
			if !rec.NativeOnly && !rec.Verified {
				reject(w, 409)
				return
			}
		}
		if !s.Frozen || s.active != 0 || s.grant != "" {
			reject(w, 409)
			return
		}
		for n := 1; n <= 2; n++ {
			if s.Providers[n].Keyring {
				if _, ok := keyring("clear", n, ""); !ok {
					reject(w, 503)
					return
				}
			}
			s.Providers[n] = provider{}
			s.keys[n] = ""
		}
	case "prepare", "selection":
		if !s.switchModel(a) {
			reject(w, 409)
			return
		}
	case "connect", "refresh", "disable", "disconnect", "enable":
		if i == 0 {
			reject(w, 400)
			return
		}
		p := &s.Providers[i]
		switch a.Op {
		case "connect":
			if a.Key == "" || strings.ContainsAny(a.Key, "\r\n") {
				reject(w, 400)
				return
			}
			original, old := *p, s.keys[i]
			p.Disabled = false
			p.Keyring = false
			s.keys[i] = a.Key
			if !s.fetch(i, true) {
				*p = original
				s.keys[i] = old
				reject(w, 403)
				return
			}
			if a.Keyring {
				if _, ok := keyring("store", i, a.Key); !ok {
					*p = original
					s.keys[i] = old
					s.save()
					reject(w, 503)
					return
				}
				p.Keyring = true
				s.keys[i] = ""
			} else if original.Keyring {
				if _, ok := keyring("clear", i, ""); !ok {
					*p = original
					s.keys[i] = old
					s.save()
					reject(w, 503)
					return
				}
			}
		case "disable":
			p.Disabled = true
		case "disconnect":
			if p.Keyring {
				if _, ok := keyring("clear", i, ""); !ok {
					reject(w, 503)
					return
				}
			}
			*p = provider{}
			s.keys[i] = ""
		case "enable", "refresh":
			if a.Op == "enable" {
				p.Disabled = false
			}
			if !s.fetch(i, true) {
				if a.Op == "enable" {
					p.Disabled = true
				}
				s.save()
				reject(w, 503)
				return
			}
		}
	case "catalog":
		for n := 1; n <= 2; n++ {
			if s.credential(n) != "" {
				s.fetch(n, false)
			}
		}
	default:
		reject(w, 400)
		return
	}
	if a.Op != "status" && a.Op != "prepare" && a.Op != "start" && !s.save() {
		s.Frozen = true
		reject(w, 500)
		return
	}
	available := [3]bool{true, s.credential(1) != "", s.credential(2) != ""}
	json.NewEncoder(w).Encode(struct {
		state
		Available [3]bool
		PID       int
	}{s.state, available, os.Getpid()})
}
