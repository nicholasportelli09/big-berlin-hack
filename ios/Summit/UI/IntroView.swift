// The opening: the name on black, the dot of its i glides up and becomes the tip of the Matterhorn, and a scan drops
// from it, drawing the mountain in neon lines. It plays on every launch and a tap skips it. The lines are 24 ridge
// profiles of the real Matterhorn seen from the north-east, sampled from the app's own 10 m height grid (swisstopo).

import SwiftUI

/// Sits over the whole app from launch until the scan has run and the map is ready.
struct IntroCover: View {
    @EnvironmentObject var state: AppState
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var showing = !IntroCover.skipped
    @State private var start = Date()

    /// Unattended and debug runs (`-summit-auto`, `-summit-photos`, `-walk`) start without it.
    static let skipped = ProcessInfo.processInfo.arguments.contains { $0.hasPrefix("-summit-") || $0 == "-walk" }

    var body: some View {
        ZStack {
            if showing {
                TimelineView(.animation) { timeline in
                    let elapsed = timeline.date.timeIntervalSince(start)
                    // Reduce Motion: the name stands still, nothing moves.
                    let time = reduceMotion ? min(elapsed, IntroDrawing.hold) : elapsed
                    Canvas { context, size in
                        IntroDrawing.draw(&context, size: size, time: time)
                    }
                }
                .ignoresSafeArea()
                .compositingGroup() // one layer, so the fade into the map is even
                .contentShape(Rectangle())
                .onTapGesture { leave() }
                .accessibilityElement()
                .accessibilityLabel("Summit is starting. Tap to skip.")
                .transition(.opacity)
                .task { await run() }
            }
        }
    }

    /// Stays for the length of the animation, then until the map is ready, but never longer than 8 s more.
    private func run() async {
        try? await Task.sleep(for: .seconds(reduceMotion ? IntroDrawing.hold : IntroDrawing.length))
        var waited = 0.0
        while !state.mapReady && waited < 8 && !Task.isCancelled {
            try? await Task.sleep(for: .milliseconds(100))
            waited += 0.1
        }
        leave()
    }

    private func leave() {
        withAnimation(.easeOut(duration: 0.45)) { showing = false }
    }
}

enum IntroDrawing {
    static let ink = Color(hex: 0x0A0A0B)
    /// The name stands until here (seconds).
    static let hold = 1.0
    /// The dot has reached the tip.
    static let glide = 1.65
    /// The scan has reached the bottom.
    static let length = 3.3

    private static let orange = Color(hex: 0xFF5A1F)
    private static let paper = Color(hex: 0xF5F5F3)

    static func draw(_ ctx: inout GraphicsContext, size: CGSize, time t: Double) {
        let w = size.width
        let h = size.height
        ctx.fill(Path(CGRect(origin: .zero, size: size)), with: .color(ink))
        let half = min(w * 0.36, 170)
        let tip = CGPoint(x: w / 2, y: h * 0.3)
        let fontSize: CGFloat = 54
        let baseline = h * 0.512

        // The name, set with a dotless i: the dot is drawn on its own, so it can leave the word.
        let font = Font.custom("Geist-Light", fixedSize: fontSize)
        let left = ctx.resolve(Text("summ").font(font).foregroundColor(paper))
        let right = ctx.resolve(Text("\u{0131}t").font(font).foregroundColor(paper))
        let room = CGSize(width: 2000, height: 400)
        let leftSize = left.measure(in: room)
        let rightSize = right.measure(in: room)
        let wordX = (w - leftSize.width - rightSize.width) / 2
        let wordTop = baseline - left.firstBaseline(in: room)
        let wordAlpha = ease(t / 0.35) * (1 - ease((t - hold) / 0.4))
        if wordAlpha > 0.003 {
            var word = ctx
            word.opacity = wordAlpha
            word.draw(left, at: CGPoint(x: wordX, y: wordTop), anchor: .topLeading)
            word.draw(right, at: CGPoint(x: wordX + leftSize.width, y: wordTop), anchor: .topLeading)
        }

        // The mountain, shown down to the scan line.
        let s = (t - glide) / (length - 0.15 - glide)
        let progress = CGFloat(1 - pow(1 - min(max(s, 0), 1), 2.2))
        let bottom = tip.y + maxY * half
        let scanY = tip.y + (bottom + 8 - tip.y) * progress
        if s > 0 {
            var mountain = ctx
            mountain.clip(to: Path(CGRect(x: 0, y: 0, width: w, height: scanY)))
            let leftX = tip.x + firstX * half
            let rightX = tip.x + lastX * half
            for (i, row) in lines.enumerated() {
                let depth = Double(i) / Double(lines.count - 1) // 0 = the farthest line
                let step = (rightX - leftX) / CGFloat(row.count - 1)
                var line = Path()
                for (j, y) in row.enumerated() {
                    let p = CGPoint(x: leftX + step * CGFloat(j), y: tip.y + y * half)
                    if j == 0 { line.move(to: p) } else { line.addLine(to: p) }
                }
                // Nearer ground hides the lines behind it.
                var body = line
                body.addLine(to: CGPoint(x: rightX, y: h))
                body.addLine(to: CGPoint(x: leftX, y: h))
                body.closeSubpath()
                mountain.fill(body, with: .color(ink))
                let alpha = 0.4 + 0.6 * depth
                let core = Color(red: 1, green: (96 + 36 * depth) / 255, blue: (40 + 36 * depth) / 255)
                mountain.stroke(line, with: .color(orange.opacity(0.1 * alpha)), style: StrokeStyle(lineWidth: 7, lineJoin: .round))
                mountain.stroke(line, with: .color(orange.opacity(0.22 * alpha)), style: StrokeStyle(lineWidth: 3.2, lineJoin: .round))
                mountain.stroke(line, with: .color(core.opacity(alpha)), style: StrokeStyle(lineWidth: 1.15, lineJoin: .round))
            }
            // The lines fade out at the sides and at the foot.
            let clear = ink.opacity(0)
            let sides = Gradient(stops: [
                .init(color: ink, location: 0), .init(color: clear, location: 0.16),
                .init(color: clear, location: 0.84), .init(color: ink, location: 1),
            ])
            let box = CGRect(x: tip.x - half - 14, y: tip.y - 20, width: half * 2 + 28, height: bottom - tip.y + 60)
            mountain.fill(Path(box), with: .linearGradient(sides, startPoint: CGPoint(x: tip.x - half, y: 0), endPoint: CGPoint(x: tip.x + half, y: 0)))
            let footTop = tip.y + (bottom - tip.y) * 0.62
            let foot = CGRect(x: box.minX, y: footTop, width: box.width, height: bottom - tip.y)
            mountain.fill(Path(foot), with: .linearGradient(Gradient(colors: [clear, ink]), startPoint: CGPoint(x: 0, y: footTop), endPoint: CGPoint(x: 0, y: bottom + 4)))

            // The scan line and the light it leaves behind.
            if s < 1.05 {
                let out = 1 - ease((s - 0.92) / 0.13)
                let wide = 26 + (half * 1.08 - 26) * min(1, progress * 1.9)
                let from = CGPoint(x: tip.x - wide, y: 0)
                let to = CGPoint(x: tip.x + wide, y: 0)
                let trail = CGRect(x: tip.x - wide, y: scanY - 54, width: wide * 2, height: 54)
                ctx.fill(Path(trail), with: .linearGradient(Gradient(colors: [orange.opacity(0), orange.opacity(0.2 * out)]), startPoint: CGPoint(x: 0, y: scanY - 54), endPoint: CGPoint(x: 0, y: scanY)))
                let halo = CGRect(x: tip.x - wide, y: scanY - 4, width: wide * 2, height: 8)
                ctx.fill(Path(halo), with: .linearGradient(Gradient(colors: [orange.opacity(0), orange.opacity(0.3 * out), orange.opacity(0)]), startPoint: from, endPoint: to))
                let hot = Color(red: 1, green: 236.0 / 255, blue: 224.0 / 255)
                let beam = CGRect(x: tip.x - wide, y: scanY - 0.75, width: wide * 2, height: 1.5)
                ctx.fill(Path(beam), with: .linearGradient(Gradient(colors: [hot.opacity(0), hot.opacity(out), hot.opacity(0)]), startPoint: from, endPoint: to))
            }
        }

        // The dot: on the i at first, then the tip of the mountain. It breathes while the map is still loading.
        let k = ease((t - hold) / (glide - hold))
        let move = CGFloat(k)
        let dotStart = CGPoint(x: wordX + leftSize.width + 0.115 * fontSize, y: baseline - 0.6625 * fontSize)
        let dot = CGPoint(x: dotStart.x + (tip.x - dotStart.x) * move, y: dotStart.y + (tip.y - dotStart.y) * move)
        let dotAlpha = ease(t / 0.35)
        let radius = 0.05 * fontSize + (2.4 - 0.05 * fontSize) * move
        let breath = t > length ? 1 + 0.18 * sin((t - length) * 3) : 1
        let glow = radius * 4.5 * CGFloat(breath)
        let glowBox = CGRect(x: dot.x - glow, y: dot.y - glow, width: glow * 2, height: glow * 2)
        ctx.fill(Path(ellipseIn: glowBox), with: .radialGradient(Gradient(colors: [orange.opacity(0.55 * dotAlpha), orange.opacity(0)]), center: dot, startRadius: 0, endRadius: glow))
        let dotColor = Color(red: 1, green: (90 + 80 * k) / 255, blue: (31 + 89 * k) / 255)
        let dotBox = CGRect(x: dot.x - radius, y: dot.y - radius, width: radius * 2, height: radius * 2)
        ctx.fill(Path(ellipseIn: dotBox), with: .color(dotColor.opacity(dotAlpha)))
    }

    private static func ease(_ x: Double) -> Double {
        let c = min(max(x, 0), 1)
        return c * c * (3 - 2 * c)
    }

    // The ridge lines, farthest first. Each row is one line across the mountain, 80 points from left to right, as the
    // distance below the tip in thousandths of the drawing's half-width. Left and right ends in the same unit:
    private static let firstX: CGFloat = -1.038
    private static let lastX: CGFloat = 0.962
    private static let maxY: CGFloat = 2.524

    private static let lines: [[CGFloat]] = profile.split(separator: "\n").map { row in
        row.split(separator: " ").map { CGFloat(Double($0) ?? 0) / 1000 }
    }

    private static let profile = """
    1623 1617 1609 1604 1596 1596 1594 1593 1587 1575 1556 1552 1540 1529 1518 1504 1495 1455 1364 1272 1248 1220 1202 1184 1164 1134 1089 1007 955 826 813 791 772 750 691 632 628 602 535 497 390 336 314 244 202 249 298 341 392 450 488 540 613 647 676 715 759 824 868 911 974 1031 1026 1013 997 1029 1088 1143 1167 1184 1199 1207 1217 1238 1242 1251 1250 1268 1257 1242
    1594 1593 1591 1592 1595 1589 1582 1578 1575 1568 1560 1551 1542 1522 1504 1489 1472 1454 1425 1354 1313 1287 1259 1222 1163 1108 1064 1022 920 741 730 726 702 681 638 578 549 512 281 252 213 196 176 159 189 238 292 330 368 404 424 452 518 606 653 708 754 802 868 911 948 956 956 936 983 1024 1066 1081 1090 1100 1096 1128 1152 1181 1191 1195 1206 1212 1204 1195
    1548 1548 1554 1561 1568 1559 1560 1556 1545 1547 1540 1542 1535 1522 1504 1483 1457 1432 1404 1383 1363 1287 1226 1156 1114 1056 1015 977 881 674 635 620 607 596 565 460 435 351 229 195 168 129 85 138 190 222 256 287 307 372 401 452 510 573 622 664 717 796 834 868 874 882 886 900 925 944 951 984 1020 1033 1047 1066 1091 1114 1132 1143 1156 1156 1153 1143
    1530 1528 1521 1524 1514 1500 1510 1520 1527 1522 1521 1519 1513 1507 1499 1483 1460 1424 1390 1335 1290 1272 1252 1183 1117 1040 1006 932 846 746 652 547 518 504 485 360 261 181 148 54 13 0 5 31 69 118 136 156 209 472 544 552 554 551 598 658 724 756 789 800 817 834 853 869 882 894 916 948 975 998 1015 1032 1048 1060 1075 1089 1094 1093 1090 1081
    1513 1502 1493 1453 1450 1466 1479 1480 1487 1491 1484 1479 1482 1481 1474 1465 1435 1400 1366 1311 1258 1161 1147 1158 1153 1131 1106 1073 1031 978 873 653 346 343 291 277 212 151 32 45 65 93 120 150 176 202 234 256 322 546 661 683 706 717 725 734 707 684 701 727 755 788 806 826 846 864 884 896 910 936 958 973 980 1002 1011 1016 1028 1043 1071 1103
    1410 1389 1372 1379 1397 1423 1441 1456 1459 1460 1453 1437 1415 1396 1396 1397 1398 1376 1330 1248 1143 1080 1080 1031 1030 1029 992 940 966 971 901 608 563 475 428 390 345 308 262 204 195 228 267 304 329 344 366 387 412 470 756 804 826 846 856 871 860 862 847 826 842 863 881 898 914 928 943 956 967 978 996 1015 1033 1051 1068 1082 1091 1106 1138 1171
    1371 1386 1392 1390 1379 1372 1376 1378 1376 1373 1377 1373 1376 1378 1372 1361 1350 1341 1273 1113 1045 954 930 924 930 867 857 863 862 851 635 606 580 542 504 465 424 398 362 319 306 363 416 445 485 512 558 612 628 799 872 908 952 1010 1051 1060 1068 1079 1077 1067 1058 1057 1056 1025 1035 1054 1070 1082 1092 1099 1105 1123 1141 1163 1184 1210 1232 1242 1249 1261
    1430 1430 1443 1444 1438 1446 1462 1464 1459 1444 1413 1406 1387 1358 1339 1324 1308 1283 1126 1088 1058 1025 987 952 919 882 843 813 790 762 732 700 667 634 598 557 516 482 454 416 388 477 571 614 639 680 717 745 945 1020 1041 1097 1148 1187 1206 1206 1214 1212 1210 1210 1209 1209 1210 1209 1209 1206 1192 1200 1206 1216 1214 1224 1244 1267 1290 1310 1330 1352 1371 1391
    1520 1517 1513 1509 1536 1544 1542 1538 1535 1535 1538 1532 1516 1491 1474 1434 1368 1235 1206 1174 1144 1109 1080 1040 999 967 935 906 875 845 816 785 753 716 678 648 618 588 546 581 628 664 702 754 795 847 1010 1095 1171 1218 1252 1271 1286 1292 1287 1287 1290 1299 1306 1314 1317 1319 1320 1319 1317 1318 1322 1322 1320 1315 1323 1340 1348 1355 1366 1382 1403 1430 1459 1487
    1614 1608 1622 1634 1624 1613 1599 1587 1580 1577 1572 1565 1555 1544 1533 1511 1486 1371 1294 1251 1207 1183 1144 1108 1076 1041 1012 988 960 934 899 865 831 797 767 735 700 654 667 728 785 839 885 926 977 1084 1183 1254 1282 1297 1313 1324 1330 1333 1337 1340 1344 1350 1356 1362 1369 1374 1378 1383 1386 1389 1392 1394 1396 1397 1399 1401 1404 1409 1414 1423 1439 1474 1512 1550
    1691 1708 1705 1691 1674 1653 1637 1624 1611 1600 1591 1584 1578 1566 1551 1530 1507 1462 1404 1336 1290 1247 1217 1184 1155 1126 1098 1074 1046 1014 981 947 913 876 842 804 760 766 817 866 928 972 1005 1044 1100 1166 1217 1268 1314 1338 1353 1363 1372 1376 1378 1386 1394 1397 1399 1405 1417 1427 1429 1433 1436 1438 1440 1442 1445 1448 1451 1456 1462 1469 1482 1497 1513 1537 1560 1590
    1799 1798 1789 1770 1729 1717 1706 1675 1645 1630 1616 1602 1588 1578 1570 1556 1540 1516 1479 1448 1418 1353 1313 1290 1253 1218 1186 1153 1122 1088 1049 1018 983 950 909 871 846 897 939 977 1019 1056 1093 1135 1178 1219 1264 1307 1350 1380 1396 1412 1417 1423 1429 1434 1440 1447 1454 1459 1464 1471 1475 1477 1479 1481 1484 1489 1493 1499 1505 1515 1525 1544 1551 1565 1591 1633 1661 1690
    1892 1863 1846 1830 1812 1785 1762 1745 1724 1698 1660 1643 1628 1614 1601 1584 1569 1552 1508 1469 1434 1407 1386 1370 1352 1322 1270 1234 1200 1163 1126 1087 1053 1009 979 941 933 982 1024 1066 1106 1146 1187 1227 1267 1312 1352 1391 1434 1456 1464 1470 1472 1476 1481 1486 1489 1493 1500 1507 1510 1512 1514 1515 1518 1522 1530 1537 1543 1551 1559 1570 1584 1601 1619 1637 1659 1682 1704 1734
    1956 1951 1937 1882 1842 1830 1808 1786 1774 1758 1726 1715 1690 1666 1648 1637 1630 1621 1598 1518 1485 1451 1433 1413 1400 1387 1357 1298 1252 1215 1187 1145 1101 1058 1026 999 1004 1053 1106 1154 1192 1227 1262 1302 1344 1385 1427 1472 1494 1512 1524 1529 1533 1535 1538 1541 1545 1551 1556 1561 1565 1569 1576 1580 1583 1590 1597 1605 1612 1626 1640 1649 1655 1668 1685 1704 1720 1734 1750 1768
    2004 1995 1982 1970 1930 1879 1849 1832 1816 1802 1795 1782 1766 1747 1722 1705 1689 1671 1652 1617 1564 1528 1510 1491 1477 1453 1412 1365 1313 1280 1245 1206 1163 1108 1112 1148 1161 1212 1258 1294 1317 1364 1390 1418 1449 1484 1526 1541 1550 1560 1569 1577 1584 1587 1588 1590 1593 1596 1606 1613 1624 1637 1647 1652 1658 1665 1671 1681 1704 1712 1717 1718 1724 1733 1744 1755 1767 1784 1824 1858
    2049 2042 2037 2033 2026 1968 1915 1876 1862 1845 1828 1820 1805 1790 1780 1764 1723 1704 1693 1679 1662 1639 1590 1568 1542 1526 1506 1443 1371 1335 1301 1262 1224 1244 1275 1295 1314 1362 1377 1410 1443 1480 1522 1536 1553 1568 1578 1586 1595 1603 1611 1618 1624 1629 1632 1634 1636 1651 1655 1664 1672 1684 1695 1706 1716 1730 1743 1753 1762 1772 1781 1784 1788 1800 1813 1844 1867 1902 1915 1917
    2078 2078 2074 2066 2058 2030 1996 1954 1901 1880 1874 1864 1853 1840 1825 1800 1784 1768 1745 1726 1708 1692 1672 1652 1626 1599 1562 1519 1470 1442 1345 1329 1363 1410 1443 1464 1481 1511 1543 1562 1574 1583 1589 1595 1604 1614 1623 1632 1640 1645 1648 1655 1666 1677 1677 1686 1689 1703 1702 1715 1712 1719 1732 1749 1763 1791 1815 1833 1844 1856 1865 1880 1896 1909 1924 1937 1954 1965 1975 1994
    2114 2110 2100 2094 2090 2083 2039 2022 1986 1947 1915 1906 1886 1870 1854 1841 1816 1806 1789 1773 1756 1738 1715 1692 1673 1641 1611 1568 1506 1451 1424 1454 1490 1520 1559 1593 1612 1630 1645 1653 1644 1635 1641 1650 1656 1664 1672 1679 1684 1687 1699 1724 1733 1748 1753 1751 1751 1754 1758 1769 1787 1798 1807 1833 1847 1862 1874 1883 1892 1900 1911 1924 1938 1947 1958 1974 1994 2016 2029 2034
    2145 2138 2132 2128 2120 2110 2075 2057 2046 2006 1958 1935 1913 1889 1876 1860 1853 1843 1831 1808 1785 1768 1751 1731 1709 1640 1578 1552 1520 1533 1547 1573 1615 1675 1720 1737 1744 1750 1759 1768 1779 1790 1801 1806 1812 1817 1820 1814 1819 1828 1830 1834 1854 1856 1852 1834 1828 1824 1834 1852 1872 1894 1902 1905 1911 1916 1929 1938 1945 1952 1962 1973 1981 1992 2003 2016 2047 2090 2115 2103
    2179 2178 2173 2169 2164 2163 2142 2088 2071 2045 1996 1963 1948 1929 1914 1898 1883 1880 1873 1859 1813 1782 1760 1733 1698 1623 1588 1562 1601 1678 1708 1734 1758 1772 1783 1792 1801 1810 1816 1822 1830 1840 1850 1861 1868 1874 1882 1888 1897 1908 1917 1923 1918 1917 1919 1920 1919 1920 1921 1926 1932 1942 1948 1956 1964 1974 1982 1992 2002 2017 2031 2043 2050 2051 2062 2096 2127 2147 2161 2212
    2219 2214 2211 2209 2205 2199 2178 2107 2081 2056 2022 1983 1964 1957 1950 1944 1924 1899 1886 1852 1780 1752 1737 1720 1688 1676 1695 1716 1736 1755 1774 1793 1809 1822 1833 1844 1851 1858 1864 1872 1878 1884 1890 1897 1903 1908 1916 1925 1938 1956 1964 1970 1973 1973 1974 1971 1970 1969 1971 1977 1984 1988 1993 2004 2023 2045 2069 2081 2088 2088 2086 2081 2084 2101 2122 2146 2162 2183 2237 2276
    2254 2251 2255 2255 2251 2245 2222 2163 2104 2082 2056 2012 1982 1980 1969 1958 1936 1909 1877 1800 1777 1758 1737 1716 1689 1697 1733 1757 1779 1800 1818 1836 1850 1862 1873 1884 1893 1902 1910 1916 1922 1929 1940 1953 1956 1964 1967 1977 1989 2001 2010 2018 2022 2022 2021 2018 2018 2020 2021 2025 2031 2040 2066 2095 2115 2124 2130 2132 2130 2130 2130 2138 2151 2175 2198 2220 2217 2262 2295 2334
    2291 2295 2306 2306 2300 2292 2274 2236 2165 2113 2093 2069 2019 1969 1951 1933 1915 1890 1862 1811 1782 1776 1746 1718 1705 1733 1764 1788 1808 1828 1847 1861 1872 1881 1908 1924 1940 1954 1967 1977 1986 2001 2014 2029 2044 2046 2056 2066 2054 2061 2081 2105 2100 2094 2085 2083 2075 2076 2085 2104 2112 2124 2142 2150 2157 2165 2176 2182 2188 2190 2196 2210 2229 2272 2284 2299 2314 2325 2346 2389
    2325 2323 2332 2337 2344 2332 2319 2294 2256 2162 2131 2112 2090 2038 1970 1938 1900 1868 1840 1810 1784 1763 1762 1781 1797 1807 1821 1846 1871 1886 1910 1918 1927 1948 1967 1976 1989 2008 2041 2067 2060 2088 2114 2128 2139 2150 2163 2173 2189 2200 2201 2195 2187 2183 2176 2167 2166 2167 2169 2176 2181 2199 2206 2209 2216 2222 2231 2243 2253 2263 2283 2315 2328 2362 2380 2387 2390 2440 2463 2524
    """
}
