import Foundation

struct RawMessage: Sendable {
    let header: Data
    let binary: Data?
    
    init(header: Data, binary: Data? = nil) {
        self.header = header
        self.binary = binary
    }
}
