package main

import (
	"encoding/json"
	"io"
	"net/http"
	"os"

	"path/filepath"
	"regexp"
	"slices"

	"sync"
	"time"
)

var codes = [3]string{"native", "ci", "cc"}
var validID = regexp.MustCompile("^[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,180}$")
var validSession = regexp.MustCompile("^[A-Za-z0-9-]{1,128}$")

type provider struct {
	Models   []string
	Updated  time.Time
	Attempt  time.Time
	Keyring  bool
	Stale    bool
	Disabled bool
}
type record struct {
	last              speed
	Model             string
	NativeOnly        bool `json:",omitempty"`
	Revision          uint64
	UnsignedReasoning bool `json:",omitempty"`
	NativeTurn        bool
	Verified          bool
}
type state struct {
	OmitUnsignedThinking bool `json:",omitempty"`
	Providers            [3]provider
	Sessions             map[string]record
	Frozen               bool
}
type gateway struct {
	state
	mu      sync.Mutex
	dir     string
	origins [3]string
	keys    [3]string
	client  http.Client
	pending map[string]proposal
	fresh   map[string]startup
	grant   string
	active  int
}

func newGateway(dir string) *gateway {
	return &gateway{dir: dir, pending: make(map[string]proposal), fresh: make(map[string]startup), state: state{Sessions: map[string]record{}},
		origins: [3]string{"https://api.anthropic.com", "https://api.cheaperinference.com", "https://api.commandcode.ai/provider"},
		client: http.Client{Timeout: 10 * time.Minute, Transport: &http.Transport{MaxIdleConnsPerHost: 12, IdleConnTimeout: 60 * time.Second},
			CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}}
}

// No third destination is available during two-provider validation.
func (s *gateway) restrictPair() {
	s.origins[2] = ""
}
func (s *gateway) save() bool {
	b, err := json.Marshal(s.state)
	if err != nil {
		return false
	}
	f, err := os.CreateTemp(s.dir, ".state-")
	if err != nil {
		return false
	}
	defer os.Remove(f.Name())
	_, err = f.Write(b)
	syncErr := f.Sync()
	closeErr := f.Close()
	if err != nil || syncErr != nil || closeErr != nil || os.Rename(f.Name(), filepath.Join(s.dir, "state.json")) != nil {
		return false
	}
	d, err := os.Open(s.dir)
	if err != nil {
		return false
	}
	defer d.Close()
	return d.Sync() == nil
}
func (s *gateway) route(id string) (int, string) {
	if id == "claude-sonnet-5-6" || id == "claude-sonnet-4-6" || id == "claude-opus-4-6" || id == "claude-haiku-4-5-20251001" {
		return 0, id
	}
	for i := 1; i <= 2; i++ {
		if s.origins[i] == "" {
			continue
		}
		for _, m := range s.Providers[i].Models {
			if "occ/"+codes[i]+"/"+m == id {
				return i, m
			}
		}
	}
	return -1, ""
}

func (s *gateway) credential(i int) string {
	p := s.Providers[i]
	if s.origins[i] == "" || p.Disabled {
		return ""
	}
	if p.Keyring {
		v, ok := keyring("lookup", i, "")
		if !ok {
			return ""
		}
		return v
	}
	return s.keys[i]
}
func auth(req *http.Request, i int, key string) {
	if i == 1 {
		req.Header.Set("X-Api-Key", key)
	} else {
		req.Header.Set("Authorization", "Bearer "+key)
	}
}

type catalog struct {
	Data []struct {
		ID        string
		Endpoints []string `json:"supported_endpoints"`
		Tools     bool
		Type      string
		Features  []string
	}
}

func (s *gateway) refresh(i int, manual bool) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.fetch(i, manual)
}
func (s *gateway) fetch(i int, manual bool) bool {
	p := &s.Providers[i]
	if !manual && time.Since(p.Updated) >= 0 && time.Since(p.Updated) < 24*time.Hour {
		return true
	}
	if !manual && p.Stale && time.Since(p.Attempt) < 24*time.Hour {
		return false
	}
	key := s.credential(i)
	if key == "" {
		return false
	}
	path := "/v1/models"
	if i == 1 {
		path += "?type=text&streaming=true"
	}
	req, err := http.NewRequest("GET", s.origins[i]+path, nil)
	if err != nil {
		return false
	}
	auth(req, i, key)
	p.Stale = true
	p.Attempt = time.Now()
	client := s.client
	client.Timeout = 8 * time.Second
	res, err := client.Do(req)
	if err != nil {
		return false
	}
	defer res.Body.Close()
	var c catalog
	if res.StatusCode != 200 || json.NewDecoder(io.LimitReader(res.Body, 4<<20)).Decode(&c) != nil {
		return false
	}
	rows := []string{}
	seen := map[string]bool{}
	for _, m := range c.Data {
		coding := m.Tools
		if i == 1 {
			coding = m.Type == "text" && slices.Contains(m.Features, "tool-use")
		}
		if !coding || !validID.MatchString(m.ID) || seen[m.ID] {
			continue
		}
		for _, endpoint := range m.Endpoints {
			if endpoint == "/v1/messages" {
				rows = append(rows, m.ID)
				seen[m.ID] = true
				break
			}
		}
	}
	if len(rows) == 0 {
		return false
	}
	p.Models = rows
	p.Updated = time.Now()
	p.Stale = false
	return s.save()
}
