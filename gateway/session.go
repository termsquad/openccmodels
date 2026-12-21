package main

import "time"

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
	old, known := s.Sessions[a.Session]
	p, waiting := s.pending[a.Session]
	delete(s.pending, a.Session)
	from, _ := s.route(a.From)
	to, _ := s.route(a.Model)
	explicit := a.Source == "picker" || (a.Source == "command" && from == to)
	sonnet := a.Requested == "sonnet" && (a.Model == "claude-sonnet-4-6" || a.Model == "claude-sonnet-5-6")
	if !validSession.MatchString(a.Session) || !explicit || from < 0 || to < 0 ||
		(a.Requested != a.Model && !sonnet) || (known && old.Model != a.From) || a.From == a.Model {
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
	s.Sessions[a.Session] = record{Model: a.Model, Revision: old.Revision + 1, NativeOnly: to == 0 && from == 0 && (!known || old.NativeOnly)}
	return true
}

// Bind the first accepted request before dispatch. Unknown or removed models
// in an existing record do not turn an old conversation into a new one.
func (s *gateway) admit(session, id string, slot int) bool {
	old, known := s.Sessions[session]
	if known {
		previous, _ := s.route(old.Model)
		if previous != slot {
			return false
		}
		if old.Model == id {
			return true
		}
	}
	s.Sessions[session] = record{Model: id, Revision: old.Revision + 1, NativeOnly: slot == 0 && (!known || old.NativeOnly)}
	if !s.save() {
		s.Frozen = true
		return false
	}
	return true
}
