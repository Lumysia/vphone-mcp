import Foundation

enum ParserState: Sendable {
    case waitingForHeader
    case waitingForPayload(length: UInt32)
}

actor ProtocolProcessor {
    private var state: ParserState = .waitingForHeader
    private var buffer: Data = Data()
    
    func process(_ data: Data) throws -> [RawMessage] {
        buffer.append(data)
        var messages: [RawMessage] = []
        
        var continueParsing = true
        while continueParsing {
            switch state {
            case .waitingForHeader:
                guard buffer.count >= ProtocolConstants.headerSize else {
                    continueParsing = false
                    break
                }
                
                let lengthBytes = buffer.subdata(in: 0..<ProtocolConstants.headerSize)
                let length = lengthBytes.withUnsafeBytes { $0.load(as: UInt32.self).bigEndian }
                
                guard length <= UInt32(ProtocolConstants.maxMessageSize) else {
                    throw BridgeError.payloadTooLarge(Int(length))
                }
                
                buffer = buffer.advanced(by: ProtocolConstants.headerSize)
                state = .waitingForPayload(length: length)
                
            case .waitingForPayload(let length):
                guard buffer.count >= length else {
                    continueParsing = false
                    break
                }
                
                let payloadData = buffer.subdata(in: 0..<Int(length))
                buffer = buffer.advanced(by: Int(length))
                
                let message = try parseRawMessage(payloadData)
                messages.append(message)
                state = .waitingForHeader
            }
        }
        
        return messages
    }
    
    func reset() {
        state = .waitingForHeader
        buffer = Data()
    }
    
    private func parseRawMessage(_ data: Data) throws -> RawMessage {
        guard let jsonEndIndex = findJSONEnd(in: data) else {
            throw BridgeError.invalidHeader
        }
        
        let jsonEndPosition = jsonEndIndex + 1
        let jsonData = data.subdata(in: 0..<jsonEndPosition)
        
        guard let binarySize = extractBinarySize(from: jsonData) else {
            return RawMessage(header: jsonData, binary: nil)
        }
        
        let binaryStartPosition = jsonEndPosition
        let expectedBinaryEnd = binaryStartPosition + binarySize
        
        guard expectedBinaryEnd <= data.count else {
            throw BridgeError.invalidMessage
        }
        
        let binaryData = data.subdata(in: binaryStartPosition..<expectedBinaryEnd)
        return RawMessage(header: jsonData, binary: binaryData)
    }
    
    private func findJSONEnd(in data: Data) -> Int? {
        var depth = 0
        var inString = false
        var escapeNext = false
        
        for (index, byte) in data.enumerated() {
            let character = Character(UnicodeScalar(byte))
            
            if escapeNext {
                escapeNext = false
                continue
            }
            
            if inString {
                if character == "\\" {
                    escapeNext = true
                } else if character == "\"" {
                    inString = false
                }
                continue
            }
            
            switch character {
            case "{":
                depth += 1
            case "}":
                depth -= 1
                if depth == 0 {
                    return index
                }
            case "\"":
                inString = true
            default:
                break
            }
        }
        
        return nil
    }
    
    private func extractBinarySize(from jsonData: Data) -> Int? {
        struct HeaderSize: Decodable {
            let size: Int
        }
        
        do {
            let header = try JSONDecoder().decode(HeaderSize.self, from: jsonData)
            return header.size
        } catch {
            return nil
        }
    }
}
