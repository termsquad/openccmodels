//go:build !linux

package main

import "os"

// Compilation is useful for portability checks. Activation requires a verified OS implementation.
func platformReady() bool                                     { return false }
func protectProcess() *os.File                                { return nil }
func keyring(action string, i int, key string) (string, bool) { return "", false }
