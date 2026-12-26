package main

import (
	"bytes"
	"encoding/json"
	"time"
)

// Latest completed stream only. No sample is serialized in the session registry.
type speed struct {
	Tokens int
	TPS    float64
}

// Observe the Messages SSE envelope after forwarding each chunk.
// Only an incomplete line is buffered, never the full response.
type streamMeter struct {
	partial                 []byte
	event                   string
	start, first, last, end time.Time
	tokens                  int
	stopped, invalid        bool
}

func (m *streamMeter) read(chunk []byte, now time.Time) {
	for len(chunk) > 0 && !m.invalid {
		line, rest, complete := bytes.Cut(chunk, []byte("\n"))
		if len(m.partial)+len(line) > 8192 {
			m.invalid = true
			return
		}
		if len(m.partial) > 0 || !complete {
			m.partial = append(m.partial, line...)
			if !complete {
				return
			}
			line = m.partial
			m.partial = nil
		}
		chunk = rest
		line = bytes.TrimSuffix(line, []byte("\r"))
		if len(line) == 0 {
			m.event = ""
			continue
		}
		if name, ok := bytes.CutPrefix(line, []byte("event:")); ok {
			m.event = string(bytes.TrimSpace(name))
			continue
		}
		data, ok := bytes.CutPrefix(line, []byte("data:"))
		if !ok {
			continue
		}
		switch m.event {
		case "message_start":
			if !m.start.IsZero() {
				m.invalid = true
				return
			}
			m.start = now
		case "content_block_delta":
			if m.first.IsZero() {
				m.first = now
			}
			m.last = now
		case "message_delta":
			var v struct {
				Usage struct {
					Output int `json:"output_tokens"`
				}
			}
			if json.Unmarshal(data, &v) != nil || v.Usage.Output <= 0 {
				m.invalid = true
				return
			}
			m.tokens = v.Usage.Output
			m.end = now
		case "message_stop":
			m.stopped = true
		case "error":
			m.invalid = true
		}
	}
}

func (m *streamMeter) result() speed {
	// Ignore short or coalesced bursts. Use the provider's cumulative output count.
	if m.invalid || !m.stopped || m.start.IsZero() || m.tokens <= 0 || m.first.Before(m.start) || m.last.Sub(m.first) < 250*time.Millisecond || m.end.Before(m.last) {
		return speed{}
	}
	return speed{Tokens: m.tokens, TPS: float64(m.tokens) / m.end.Sub(m.start).Seconds()}
}
