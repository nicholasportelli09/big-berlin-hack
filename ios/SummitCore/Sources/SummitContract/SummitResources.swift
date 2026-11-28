import Foundation

/// Where the backend finds its files. The layout under `root` is the repo's own layout, so the Mac (tests) points
/// `root` at the repo and the iPhone app copies the same folders into its bundle:
///
///     root/shared/tools.json, specialists.json, prompts/*.txt
///     root/terrain/public/data/ (terrain.json, heightmap_u16.bin, places.json, routes.geojson, slf_*.json)
///     root/data/content/ (knowledge packs, from lane/content)
///     models/ (GGUF base + adapters; large, never in git; on the phone in Application Support)
///
/// `bulletinCache` is a writable folder for SLF bulletins downloaded at run time (`BulletinRefresher`); when it
/// holds a bulletin, it wins over the copy shipped in `terrainData`.
public struct SummitResources: Sendable {
    public let root: URL
    public let modelsDirectory: URL
    /// The knowledge packs. Default `root/data/content`; on the Mac it can point at a snapshot of `lane/content`
    /// until the packs are merged into main (`SUMMIT_CONTENT_DIR`).
    public let contentDirectory: URL?
    /// Writable folder of refreshed SLF bulletins (nil = only the shipped copy).
    public let bulletinCache: URL?

    public init(root: URL, modelsDirectory: URL? = nil, contentDirectory: URL? = nil, bulletinCache: URL? = nil) {
        self.root = root
        self.modelsDirectory = modelsDirectory ?? root.appending(path: "models", directoryHint: .isDirectory)
        self.contentDirectory = contentDirectory
        self.bulletinCache = bulletinCache
    }

    public var toolsFile: URL { root.appending(path: "shared/tools.json") }
    public var specialistsFile: URL { root.appending(path: "shared/specialists.json") }
    public var terrainData: URL { root.appending(path: "terrain/public/data", directoryHint: .isDirectory) }
    public var contentPacks: URL {
        contentDirectory ?? root.appending(path: "data/content", directoryHint: .isDirectory)
    }

    public func file(_ relativePath: String) -> URL { root.appending(path: relativePath) }

    public func text(_ relativePath: String) throws -> String {
        try String(contentsOf: file(relativePath), encoding: .utf8)
    }

    public func loadSchema() throws -> ToolSchema { try ToolSchema(contentsOf: toolsFile) }
    public func loadCatalog() throws -> SpecialistCatalog { try SpecialistCatalog(contentsOf: specialistsFile) }
}
