import Foundation
import Virtualization

actor BridgeCore: UDSConnectionDelegate, UDSServerDelegate, VsockRelayDelegate {
    private let udsServer: UDSServer
    private let vsockRelay: VsockRelay
    private var clientProcessors: [ClientIdentifier: ProtocolProcessor] = [:]
    private var pendingRequests: [String: ClientIdentifier] = [:]
    private var vsockProcessor: ProtocolProcessor = ProtocolProcessor()
    private var activeConnections: [ClientIdentifier: UDSConnection] = [:]
    
    init(socketDevice: VZVirtioSocketDevice, socketPath: String = ProtocolConstants.defaultSocketPath) async throws {
        var udsServer: UDSServer?
        var vsockRelay: VsockRelay?
        var initError: Error?
        
        do {
            udsServer = try UDSServer(socketPath: socketPath, delegate: nil)
        } catch {
            initError = error
        }
        
        if initError == nil {
            vsockRelay = VsockRelay(socketDevice: socketDevice, delegate: nil)
        }
        
        guard let udsServer = udsServer, let vsockRelay = vsockRelay else {
            throw initError ?? BridgeError.internalError("Failed to initialize")
        }
        
        self.udsServer = udsServer
        self.vsockRelay = vsockRelay
        
        await self.udsServer.setDelegate(self)
        await self.vsockRelay.setDelegate(self)
    }
    
    func start() async throws {
        try await vsockRelay.connect()
        try await udsServer.start()
    }
    
    func stop() async {
        await udsServer.stop()
        await vsockRelay.disconnect()
        clientProcessors.removeAll()
        pendingRequests.removeAll()
        activeConnections.removeAll()
    }
    
    nonisolated func connectionDidReceiveData(_ connection: UDSConnection, data: Data) {
        Task {
            await handleUDSData(connection: connection, data: data)
        }
    }
    
    nonisolated func connectionDidClose(_ connection: UDSConnection) {
        Task {
            await handleUDSClose(connection: connection)
        }
    }
    
    nonisolated func serverDidAcceptConnection(_ connection: UDSConnection) {
        Task {
            await handleNewConnection(connection)
        }
    }
    
    nonisolated func serverDidFail(error: Error) {
        Task {
            await handleServerError(error)
        }
    }
    
    nonisolated func relayDidReceiveData(_ data: Data) {
        Task {
            await handleVsockData(data)
        }
    }
    
    nonisolated func relayDidConnect() {
        Task {
            await handleVsockConnect()
        }
    }
    
    nonisolated func relayDidDisconnect(error: Error?) {
        Task {
            await handleVsockDisconnect(error: error)
        }
    }
    
    private func handleUDSData(connection: UDSConnection, data: Data) async {
        let identifier = connection.identifier
        
        guard let processor = clientProcessors[identifier] else {
            return
        }
        
        do {
            let messages = try await processor.process(data)
            
            for message in messages {
                if let requestID = extractRequestID(from: message.header) {
                    pendingRequests[requestID] = identifier
                }
                
                let framedMessage = frameMessage(message)
                try await vsockRelay.send(framedMessage)
            }
        } catch {
            await connection.stop()
            cleanupClient(identifier)
        }
    }
    
    private func handleUDSClose(connection: UDSConnection) async {
        let identifier = connection.identifier
        cleanupClient(identifier)
    }
    
    private func handleNewConnection(_ connection: UDSConnection) async {
        let identifier = connection.identifier
        activeConnections[identifier] = connection
        clientProcessors[identifier] = ProtocolProcessor()
    }
    
    private func handleServerError(_ error: Error) async {
    }
    
    private func handleVsockData(_ data: Data) async {
        do {
            let messages = try await vsockProcessor.process(data)
            
            for message in messages {
                guard let requestID = extractRequestID(from: message.header),
                      let clientID = pendingRequests.removeValue(forKey: requestID),
                      let connection = activeConnections[clientID] else {
                    continue
                }
                
                let framedMessage = frameMessage(message)
                try await connection.send(framedMessage)
            }
        } catch {
        }
    }
    
    private func handleVsockConnect() async {
    }
    
    private func handleVsockDisconnect(error: Error?) async {
        for connection in activeConnections.values {
            await connection.stop()
        }
        clientProcessors.removeAll()
        pendingRequests.removeAll()
        activeConnections.removeAll()
    }
    
    private func cleanupClient(_ identifier: ClientIdentifier) {
        clientProcessors.removeValue(forKey: identifier)
        activeConnections.removeValue(forKey: identifier)
        
        pendingRequests = pendingRequests.filter { $0.value != identifier }
    }
    
    private func extractRequestID(from data: Data) -> String? {
        struct RequestIDWrapper: Decodable {
            let id: SendableValue
        }
        
        do {
            let wrapper = try JSONDecoder().decode(RequestIDWrapper.self, from: data)
            
            switch wrapper.id {
            case .string(let s):
                return s
            case .int(let i):
                return String(i)
            case .double(let d):
                return String(d)
            default:
                return nil
            }
        } catch {
            return nil
        }
    }
    
    private func frameMessage(_ message: RawMessage) -> Data {
        var framed = Data()
        
        let headerSize = UInt32(message.header.count).bigEndian
        withUnsafeBytes(of: headerSize) { framed.append(contentsOf: $0) }
        
        framed.append(message.header)
        
        if let binary = message.binary {
            framed.append(binary)
        }
        
        return framed
    }
}
