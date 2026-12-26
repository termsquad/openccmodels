package main

import "time"

// Fresh IDs require a positive SessionStart signal over the control channel.
// Headless startup can omit model. Never persist an unused authorization.
type startup struct {
	model string
	until time.Time
}

func (s *gateway) start(a action) bool {
	if a.Source != "startup" || !validSession.MatchString(a.Session) {
		return false
	}
	if _, known := s.Sessions[a.Session]; known {
		return false
	}
	if slot, _ := s.route(a.Model); a.Model != "" && slot < 0 {
		return false
	}
	now := time.Now()
	for id, item := range s.fresh {
		if !now.Before(item.until) {
			delete(s.fresh, id)
		}
	}
	if _, exists := s.fresh[a.Session]; exists {
		return false
	}
	s.fresh[a.Session] = startup{a.Model, now.Add(30 * time.Minute)}
	return true
}

func (s *gateway) binding(id string) (record, bool) {
	if rec, ok := s.Sessions[id]; ok {
		return rec, rec.Model != ""
	}
	item, ok := s.fresh[id]
	return record{Model: item.model, NativeOnly: true}, ok && time.Now().Before(item.until)
}

// A proposal is not an authorization. It is local to this process, short-lived,
// bound to the current session revision and consumed even on a mismatch.
type proposal struct {
	from, to, source, requested string
	revision                    uint64
	until                       time.Time
}

// Called under the same lock as request admission. Only the control certificate
// can reach this path. The CLI also reports fast mode as "command", so a
// command cannot authorize sending history to another provider.
func (s *gateway) switchModel(a action) bool {
	old, known := s.binding(a.Session)
	p, waiting := s.pending[a.Session]
	delete(s.pending, a.Session)
	from, _ := s.route(a.From)
	to, _ := s.route(a.Model)
	explicit := a.Source == "picker" || (a.Source == "command" && from == to)
	sonnet := a.Requested == "sonnet" && (a.Model == "claude-sonnet-4-6" || a.Model == "claude-sonnet-5-6")
	if !validSession.MatchString(a.Session) || !explicit || from < 0 || to < 0 ||
		(a.Requested != a.Model && !sonnet) || !known || old.Model != a.From || a.From == a.Model {
		return false
	}
	now := time.Now()
	if a.Op == "prepare" {
		for id, other := range s.pending {
			if !now.Before(other.until) {
				delete(s.pending, id)
			}
		}
		s.pending[a.Session] = proposal{a.From, a.Model, a.Source, a.Requested, old.Revision, now.Add(30 * time.Second)}
		return true
	}
	if !waiting || !now.Before(p.until) || p.from != a.From || p.to != a.Model || p.requested != a.Requested || p.source != a.Source || p.revision != old.Revision {
		return false
	}
	delete(s.fresh, a.Session)
	s.Sessions[a.Session] = record{Model: a.Model, Revision: old.Revision + 1, UnsignedReasoning: old.UnsignedReasoning, NativeOnly: to == 0 && from == 0 && old.NativeOnly}
	return true
}

// The data plane can consume a verified startup once. An unmatched ID
// (including a fork or a resume after lost state) never creates a binding.
func (s *gateway) admit(session, id string, slot int) bool {
	old, known := s.binding(session)
	if !known {
		return false
	}
	if old.Model != "" {
		previous, _ := s.route(old.Model)
		if previous != slot {
			return false
		}
		if old.Revision > 0 && old.Model == id {
			return true
		}
	}
	delete(s.fresh, session)
	s.Sessions[session] = record{Model: id, Revision: old.Revision + 1, UnsignedReasoning: old.UnsignedReasoning, NativeOnly: slot == 0 && old.NativeOnly}
	if !s.save() {
		s.Frozen = true
		return false
	}
	return true
}
