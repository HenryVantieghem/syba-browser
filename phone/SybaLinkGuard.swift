import Foundation

/// SYBA's address check for the iPhone: the list of known scam sites and the same rules the SYBA app uses, on this phone
/// only. Nothing about a visited page is sent anywhere.
enum SybaLinkGuard {
  private static let list = Task.detached(priority: .userInitiated) { () -> Set<String> in
    guard let file = Bundle.main.url(forResource: "ScamSites", withExtension: "txt"),
      let text = try? String(contentsOf: file, encoding: .utf8)
    else { return [] }
    return Set(text.split(separator: "\n").map(String.init))
  }
  private static var scams: Set<String> = []

  /// Every page waits for the list, so the first page after a start is checked too.
  static func ready() async {
    if scams.isEmpty { scams = await list.value }
  }

  static func host(of url: URL?) -> String? {
    guard let url, let scheme = url.scheme?.lowercased(), scheme == "http" || scheme == "https", let host = url.host() else { return nil }
    let name = host.lowercased().trimmingCharacters(in: CharacterSet(charactersIn: "."))
    return name.isEmpty ? nil : name
  }

  static func isListed(_ url: URL?) -> Bool {
    guard let host = host(of: url), !SafeDomains.contains(host) else { return false }
    let parts = host.split(separator: ".")
    return parts.indices.contains { scams.contains(parts[$0...].joined(separator: ".")) }
  }

  /// The warning for a page a person is about to open, or nil when it may open.
  static func warning(for url: URL?) -> PageFailure? {
    guard let url, let host = host(of: url) else { return nil }
    let reasons: [String]
    if isListed(url) {
      reasons = [String(localized: "It’s on SYBA’s list of known scam sites.")]
    } else {
      let report = LinkHeuristics.check(url.absoluteString)
      guard report.verdict == .stop else { return nil }
      reasons = report.findings.sorted { $0.points > $1.points }.map(\.message)
    }
    return PageFailure(
      kind: .scam,
      title: String(localized: "SYBA Stopped This Page"),
      message: String(localized: "\(host) looks like a scam. It hasn’t opened, and it got nothing from you."),
      failingURL: url,
      canVisitAnyway: true,
      reasons: reasons
    )
  }
}
