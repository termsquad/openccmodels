"""Test-only observation at the input of the Go mock gateway. No header forwarding."""
from pathlib import Path
import sys
p=Path(sys.argv[1])
s=p.read_text()
needle='if slot != 0 {'
assert s.count(needle)==1
p.write_text(s.replace(needle, '''{
    // Only the disposable lab supervisor reads this private temporary file.
    // The exported evidence contains match counts only.
    sid:=r.Header.Get("X-Claude-Code-Session-Id")
    policy, err:=os.ReadFile("private/hold")
    if err!=nil && !os.IsNotExist(err) {w.WriteHeader(503);return}
    allowed:=err==nil && (string(policy)=="fixture" || (slot==0 && sid!="" && string(policy)==sid))
    entry, _ := json.Marshal([]any{sid,slot,allowed})
    f, err := os.OpenFile("private/receipts",os.O_APPEND|os.O_CREATE|os.O_WRONLY,0600)
    if err != nil { w.WriteHeader(500); return }
    _,err=f.Write(append(entry,10))
    f.Close()
    if err != nil { w.WriteHeader(500); return }
    if !allowed { w.WriteHeader(403);return }
}
''' + needle))
