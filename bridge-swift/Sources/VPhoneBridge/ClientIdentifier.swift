import os

struct ClientIdentifier: Hashable, Sendable {
    let id: UInt64
    
    private static let lock = OSAllocatedUnfairLock()
    private static var counter: UInt64 = 0
    
    static func generate() -> ClientIdentifier {
        lock.withLock {
            counter &+= 1
            return ClientIdentifier(id: counter)
        }
    }
}
