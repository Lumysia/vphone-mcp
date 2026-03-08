import Foundation
import Network

protocol UDSConnectionDelegate: AnyObject, Sendable {
    func connectionDidReceiveData(_ connection: UDSConnection, data: Data)
    func connectionDidClose(_ connection: UDSConnection)
}

actor UDSConnection: Sendable {
    let identifier: ClientIdentifier
    private let connection: NWConnection
    private weak var delegate: UDSConnectionDelegate?
    private let queue: DispatchQueue
    
    init(connection: NWConnection, delegate: UDSConnectionDelegate) {
        self.identifier = ClientIdentifier.generate()
        self.connection = connection
        self.delegate = delegate
        self.queue = DispatchQueue(label: "com.vphone.bridge.connection.\(identifier.id)")
    }
    
    func start() {
        connection.stateUpdateHandler = { [weak self] state in
            Task { [weak self] in
                await self?.handleState(state)
            }
        }
        connection.start(queue: queue)
        receiveNext()
    }
    
    func stop() {
        connection.cancel()
    }
    
    func send(_ data: Data) async throws {
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
            connection.send(content: data, completion: .contentProcessed { error in
                if let error = error {
                    continuation.resume(throwing: error)
                } else {
                    continuation.resume()
                }
            })
        }
    }
    
    private func handleState(_ state: NWConnection.State) {
        switch state {
        case .ready:
            receiveNext()
        case .failed:
            notifyClose()
        case .cancelled:
            notifyClose()
        default:
            break
        }
    }
    
    private func receiveNext() {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 65536) { [weak self] data, _, _, error in
            Task { [weak self] in
                if let data = data, !data.isEmpty {
                    await self?.notifyDataReceived(data)
                }
                if error == nil {
                    await self?.receiveNext()
                } else {
                    await self?.notifyClose()
                }
            }
        }
    }
    
    private func notifyDataReceived(_ data: Data) {
        delegate?.connectionDidReceiveData(self, data: data)
    }
    
    private func notifyClose() {
        delegate?.connectionDidClose(self)
    }
}
