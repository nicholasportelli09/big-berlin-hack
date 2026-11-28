import Foundation
import SummitContract
import SummitTools
import Testing

@Suite struct GeoMaths {
    @Test func lv95MatchesSwisstopo() {
        // Matterhorn summit, swisstopo: about 2'617'050 / 1'091'670.
        let p = Geo.lv95(lat: 45.97639, lon: 7.65861)
        #expect(abs(p.e - 2_617_050) < 5 && abs(p.n - 1_091_670) < 5)
        let back = Geo.wgs84(e: p.e, n: p.n)
        #expect(abs(back.lat - 45.97639) < 0.0001 && abs(back.lon - 7.65861) < 0.0001)
        #expect(Geo.swissGrouped(p.e) == "2'617'049")
    }

    @Test func distanceBearingCompass() {
        let hut = (lat: 45.98214, lon: 7.67695), summit = (lat: 45.97639, lon: 7.65861)
        let d = Geo.distanceM(hut, summit)
        #expect(d > 1_400 && d < 1_700)
        #expect(Geo.compassWord(Geo.bearingDeg(hut, summit)) == "south-west" || Geo.compassWord(Geo.bearingDeg(hut, summit)) == "west")
        let ahead = Geo.destination(from: hut, bearingDeg: 90, distanceM: 150)
        #expect(abs(Geo.distanceM(hut, ahead) - 150) < 0.5)
        #expect(Spoken.digits("+41 144") == "4 1 1 4 4")
    }
}

@Suite struct RegionFiles {
    @Test func placesAndAliases() throws {
        let places = try ToolPaths.data.places()
        #expect(places.places.count == 18)
        #expect(places.place(named: "hornli hut")?.name == "Hörnli hut")
        #expect(places.nearest(to: (45.98214, 7.67695))?.place.name == "Hörnli hut")
    }

    @Test func heightGridIsRight() throws {
        let grid = try ToolPaths.data.grid()
        let summit = try #require(grid.elevationM(lat: 45.97639, lon: 7.65861))
        #expect(abs(summit - 4_478) < 40)  // the summit cell; 10 m cells smooth the very top
        let hut = try #require(grid.elevationM(lat: 45.98214, lon: 7.67695))
        #expect(abs(hut - 3_260) < 40)
        // The Hörnli ridge below the summit is steep; Zermatt's valley floor is not.
        let ridge = try #require(grid.slope(lat: 45.9785, lon: 7.6640, radiusCells: 2))
        let village = try #require(grid.slope(lat: 46.01754, lon: 7.74657, radiusCells: 2))
        #expect(ridge.angleDeg > 30 && village.angleDeg < 20)
        #expect(grid.elevationM(lat: 46.5, lon: 7.0) == nil)  // outside the region
    }

    @Test(.enabled(if: ToolPaths.hasContent)) func packsLoad() throws {
        // place_regions.json is optional: without it the bulletin region comes from slf_regions.geojson.
        for pack in ContentPacks.Pack.allCases where pack != .placeRegions { _ = try ToolPaths.data.packs.pack(pack) }
        let crevasse = try #require(try ToolPaths.data.packs.entry(.hazards, id: "crevasse"))
        let card = ContentPacks.card(kind: "hazard", entry: crevasse)
        #expect(card.title == "Crevasses" && !card.summary.isEmpty && !card.sources.isEmpty)
        #expect(Wording.violations(in: card.summary).isEmpty)
    }
}
