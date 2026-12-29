import QtQuick
// Dark glass. The backdrop behind it is already blurred, so a tint and a hairline are enough (and need no GPU effects).
Rectangle {
    property real tint: .62
    property Item scene
    color: Qt.rgba(.05, .05, .055, tint); border.width: 1; border.color: Qt.rgba(1, 1, 1, .15)
}
