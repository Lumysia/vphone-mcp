enum ProtocolConstants {
    static let headerSize: Int = 4
    static let maxPayloadSize: Int = 4_194_304
    static let maxMessageSize: Int = 16_777_216
    static let protocolVersion: Int = 1
    static let vsockPort: UInt32 = 1337
    static let maxConcurrentClients: Int = 5
    static let defaultSocketPath: String = "~/.vphone/bridge.sock"
}
