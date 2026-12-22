// Ten times a second: every window on a screen, and the app in front. Prints each new one as it is first seen.
import AppKit
setvbuf(stdout, nil, _IOLBF, 0)
var seen = Set<String>()
while true {
    let all = CGWindowListCopyWindowInfo([.optionAll], kCGNullWindowID) as? [[String: Any]] ?? []
    for w in all {
        let owner = w[kCGWindowOwnerName as String] as? String ?? "?"
        let on = (w[kCGWindowIsOnscreen as String] as? Bool) ?? false
        let id = w[kCGWindowNumber as String] as? Int ?? 0
        let pid = w[kCGWindowOwnerPID as String] as? Int ?? 0
        let line = "\(on ? "onscreen" : "hidden") \(id) \(pid) \(owner)"
        if (on || owner.contains("docket")) && seen.insert(line).inserted { print(line) }
    }
    RunLoop.current.run(until: Date(timeIntervalSinceNow: 0.1))
    let front = "front \(NSWorkspace.shared.frontmostApplication?.localizedName ?? "?")"
    if seen.insert(front).inserted { print(front) }
}
