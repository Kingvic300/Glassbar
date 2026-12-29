import QtQuick
// Clear glass, like on the desktop: the wallpaper behind the pane, blurred, with a bit of black, soft light and a bright rim. Painted, so it needs no GPU effects.
Item {
    id: g
    property real tint: .30          // how much black
    property real radius: 12
    property Item scene
    property Item behind: scene ? scene.blurred : null
    property bool ready: behind && behind.status === Image.Ready && (scene.k === undefined || scene.k > .97 || scene.k < .03)
    onReadyChanged: if (ready) c.requestPaint()
    Rectangle { anchors.fill: parent; radius: g.radius; color: Qt.rgba(.05, .05, .055, .55); visible: !c.done }
    Canvas {
        id: c; anchors.fill: parent; property bool done: false
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        function pane(x, d, r) {
            var w = width - 2*d, h = height - 2*d; r = Math.max(.1, Math.min(r - d, w/2, h/2)); x.beginPath(); x.moveTo(d + r, d); x.arcTo(d + w, d, d + w, d + h, r); x.arcTo(d + w, d + h, d, d + h, r); x.arcTo(d, d + h, d, d, r); x.arcTo(d, d, d + w, d, r); x.closePath()
        }
        onPaint: {
            var x = getContext("2d"), b = g.behind; x.reset(); if (!b || b.status !== Image.Ready || width < 2 || height < 2) return
            x.save(); pane(x, 0, g.radius); x.clip()
            var p = g.mapToItem(g.scene, 0, 0), z = b.zoom, W = g.scene.width, H = g.scene.height, iw = b.implicitWidth, ih = b.implicitHeight, k = Math.max(W/iw, H/ih)*z
            x.drawImage(b, W/2 - iw*k/2 - p.x, H/2 - ih*k/2 - p.y, iw*k, ih*k)
            x.fillStyle = Qt.rgba(.02, .02, .025, g.tint); x.fillRect(0, 0, width, height)
            var l = x.createLinearGradient(0, 0, 0, Math.min(height, 130)); l.addColorStop(0, Qt.rgba(1, 1, 1, .15)); l.addColorStop(.35, Qt.rgba(1, 1, 1, .05)); l.addColorStop(1, Qt.rgba(1, 1, 1, 0)); x.fillStyle = l; x.fillRect(0, 0, width, height)
            pane(x, 1.5, g.radius); x.strokeStyle = Qt.rgba(1, 1, 1, .08); x.lineWidth = 1; x.stroke()
            var r = x.createLinearGradient(0, 0, width, height); r.addColorStop(0, Qt.rgba(1, 1, 1, .8)); r.addColorStop(.25, Qt.rgba(1, 1, 1, .32)); r.addColorStop(.55, Qt.rgba(1, 1, 1, .15)); r.addColorStop(.82, Qt.rgba(1, 1, 1, .26)); r.addColorStop(1, Qt.rgba(1, 1, 1, .6)); pane(x, .5, g.radius); x.strokeStyle = r; x.lineWidth = 1; x.stroke()
            x.restore(); done = true
        }
    }
}
