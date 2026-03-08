enum BridgeError: Error, Sendable {
    case connectionClosed
    case connectionFailed(String)
    case invalidHeader
    case invalidMessage
    case payloadTooLarge(Int)
    case encodingFailed
    case decodingFailed(String)
    case timeout
    case vsockUnavailable
    case clientLimitReached
    case internalError(String)
}
