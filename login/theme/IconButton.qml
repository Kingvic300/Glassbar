import QtQuick
Rectangle {
    id: b
    property string icon
    property string tip
    property real s: 1
    signal clicked()
    width: 38*s; height: 34*s; radius: 8*s; activeFocusOnTab: true
    color: a.pressed ? Qt.rgba(1,1,1,.2) : a.containsMouse || activeFocus ? Qt.rgba(1,1,1,.12) : "transparent"
    Image { anchors.centerIn: parent; source: "icons/" + b.icon + ".svg"; width: 18*b.s; height: width; sourceSize: Qt.size(width*2, width*2) }
    MouseArea { id: a; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: b.clicked() }
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed: clicked()
    Accessible.role: Accessible.Button; Accessible.name: tip
    Rectangle {
        visible: a.containsMouse && b.tip !== ""; anchors.bottom: parent.top; anchors.bottomMargin: 14*b.s; anchors.horizontalCenter: parent.horizontalCenter
        width: t.width + 20*b.s; height: t.height + 12*b.s; radius: 7*b.s; color: "#1b1b1d"; border.width: 1; border.color: Qt.rgba(1,1,1,.15)
        Text { id: t; anchors.centerIn: parent; text: b.tip; color: "#f2f2f2"; font.family: "Open Sans"; font.pixelSize: 12*b.s }
    }
}
