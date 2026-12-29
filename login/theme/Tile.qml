import QtQuick
// Icon over a word, used in the power menu.
Rectangle {
    id: b
    property string icon
    property string label
    property real s: 1
    signal clicked()
    width: 104*s; height: 92*s; radius: 12*s; activeFocusOnTab: true
    color: a.pressed ? Qt.rgba(1,1,1,.2) : a.containsMouse || activeFocus ? Qt.rgba(1,1,1,.13) : Qt.rgba(1,1,1,.05)
    Behavior on color { ColorAnimation { duration: 120 } }
    Column { anchors.centerIn: parent; spacing: 10*b.s
        Image { anchors.horizontalCenter: parent.horizontalCenter; source: "icons/" + b.icon + ".svg"; width: 24*b.s; height: width; sourceSize: Qt.size(width*2, width*2) }
        Text { anchors.horizontalCenter: parent.horizontalCenter; text: b.label; color: "#f2f2f2"; font.family: "Open Sans"; font.pixelSize: 13*b.s } }
    MouseArea { id: a; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: b.clicked() }
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed: clicked()
    Accessible.role: Accessible.Button; Accessible.name: label
}
