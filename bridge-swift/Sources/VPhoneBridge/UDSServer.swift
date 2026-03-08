import Foundation
import Network

protocol UDSServerDelegate: AnyObject, Sendable {
    func serverDidAcceptConnection(_ connection: UDSConnection)
    func serverDidFail(error: Error)
}

actor UDSServer: Sendable {
    private let listener: NWListener
    private weak var delegate: UDSServerDelegate?
    private var activeConnections: [ClientIdentifier: UDSConnection] = [:]
    private let socketPath: String
    private let queue: DispatchQueue
    
    init(socketPath: String, delegate: (any UDSServerDelegate)?) throws {
        self.socketPath = Self.expandPath(socketPath)
        self.delegate = delegate
        self.queue = DispatchQueue(label: "com.vphone.bridge.server")
        
        try Self.cleanupSocketFile(at: self.socketPath)
        
        let params = NWParameters(tls: nil, tcp: .init())
        params.allowLocalEndpointReuse = true
        self.listener = try NWListener(using: params)
    }
    
    func start() async throws {
        listener.stateUpdateHandler = { [weak self] state in
            Task { [weak self] in
                await self?.handleListenerState(state)
            }
        }
        
        listener.newConnectionHandler = { [weak self] newConnection in
            Task { [weak self] in
                await self?.acceptConnection(newConnection)
            }
        }
        
        listener.start(queue: queue)
    }
    
    func stop() async {
        for connection in activeConnections.values {
            await connection.stop()
        }
        activeConnections.removeAll()
        listener.cancel()
    }
    
    func removeConnection(_ identifier: ClientIdentifier) {
        activeConnections.removeValue(forKey: identifier)
    }
    
    func setDelegate(_ delegate: UDSServerDelegate) {
        self.delegate = delegate
    }
    
    private func handleListenerState(_ state: NWListener.State) {
        switch state {
        case .ready:
            setSocketFilePermissions()
        case .failed(let error):
            delegate?.serverDidFail(error: error)
        default:
            break
        }
    }
    
    private func acceptConnection(_ connection: NWConnection) async {
        guard activeConnections.count < ProtocolConstants.maxConcurrentClients else {
            connection.cancel()
            delegate?.serverDidFail(error: BridgeError.clientLimitReached)
            return
        }
        
        let udsConnection = UDSConnection(connection: connection, delegate: self)
        activeConnections[udsConnection.identifier] = udsConnection
        await udsConnection.start()
        delegate?.serverDidAcceptConnection(udsConnection)
    }
    
    private func setSocketFilePermissions() {
        let fileManager = FileManager.default
        do {
            try fileManager.setAttributes([.posixPermissions: 0o600], ofItemAtPath: socketPath)
        } catch {
            delegate?.serverDidFail(error: error)
        }
    }
    
    private static func expandPath(_ path: String) -> String {
        guard path.hasPrefix("~") else { return path }
        let home = FileManager.default.homeDirectoryForCurrentUser.path
        return path.replacingOccurrences(of: "~", with: home, range: path.range(of: "~"))
    }
    
    private static func cleanupSocketFile(at path: String) throws {
        let fileManager = FileManager.default
        if fileManager.fileExists(atPath: path) {
            try fileManager.removeItem(atPath: path)
        }
        
        let directory = (path as NSString).deletingLastPathComponent
        if !fileManager.fileExists(atPath: directory) {
            try fileManager.createDirectory(atPath: directory, withIntermediateDirectories: true)
        }
    }
}

extension UDSServer: UDSConnectionDelegate {
    nonisolated func connectionDidReceiveData(_ connection: UDSConnection, data: Data) {
    }
    
    nonisolated func connectionDidClose(_ connection: UDSConnection) {
        Task {
            await removeConnection(connection.identifier)
        }
    }
}
