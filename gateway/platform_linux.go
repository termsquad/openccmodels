package main

import (
	"bytes"
	"os"
	"os/exec"
	"strings"
	"syscall"
)

func platformReady() bool {
	if os.Getuid() == 0 {
		return false
	}
	release, err := os.ReadFile("/proc/sys/kernel/osrelease")
	return err == nil && !bytes.Contains(bytes.ToLower(release), []byte("microsoft"))
}
func protectProcess() *os.File {
	if syscall.Setrlimit(syscall.RLIMIT_CORE, &syscall.Rlimit{}) != nil {
		os.Exit(1)
	}
	if _, _, e := syscall.Syscall(syscall.SYS_PRCTL, syscall.PR_SET_DUMPABLE, 0, 0); e != 0 {
		os.Exit(1)
	}
	lock, err := os.OpenFile("gateway.lock", os.O_CREATE|os.O_RDWR, 0600)
	if err != nil || syscall.Flock(int(lock.Fd()), syscall.LOCK_EX|syscall.LOCK_NB) != nil {
		os.Exit(1)
	}
	return lock
}

// Never pass provider keys in process arguments or return them in management responses.
func keyring(action string, i int, key string) (string, bool) {
	if labBuild || pairHome != "" {
		return "", false
	}
	args := []string{action}
	if action == "store" {
		args = append(args, "--label=OpenCCModels "+codes[i])
	}
	args = append(args, "application", "openccmodels", "provider", codes[i])
	cmd := exec.Command("/usr/bin/secret-tool", args...)
	if action == "store" {
		cmd.Stdin = strings.NewReader(key)
	}
	b, err := cmd.Output()
	return strings.TrimSuffix(string(b), "\n"), err == nil
}
