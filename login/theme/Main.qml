import QtQuick
import QtQuick.Shapes
import QtQml.Models

Rectangle {
    id: root
    width: 1920; height: 1080; color: "black"
    readonly property real s: Math.max(.6, Math.min(width/1920, height/1080))
    readonly property color accent: config.accent || "#dd9ae6"
    readonly property bool primary: typeof primaryScreen === "undefined" || primaryScreen
    property int user: Math.max(0, userModel.lastIndex)
    property int session: Math.max(0, sessionModel.lastIndex)
    property bool awake: false         // false: clock only. true: sign-in
    property real k: awake ? 1 : 0     // the one value every wake animation follows
    property bool busy: false
    property bool bad: false
    property string note: ""
    property string open: ""           // "", "session" or "power"
    Behavior on k { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }

    Instantiator { id: users; model: userModel; delegate: QtObject { property string login: model.name; property string real: model.realName } }
    Instantiator { id: sessions; model: sessionModel; delegate: QtObject { property string title: model.name } }
    readonly property var who: users.count > user ? users.objectAt(user) : null

    function wake() { awake = true; rest.restart(); if (!pass.activeFocus && !name.activeFocus) pass.forceActiveFocus() }
    function sleepy() { if (busy) return; open = ""; kb.on = false; pass.text = ""; eye.shown = false; note = ""; bad = false; awake = false; pass.forceActiveFocus() }
    function go() {
        if (busy) return
        var u = who ? who.login : name.text
        if (!u) { name.forceActiveFocus(); return }
        busy = true; open = ""; note = ""; bad = false; giveUp.restart()
        sddm.login(u, pass.text, session)
    }
    function failed() { giveUp.stop(); busy = false; awake = true; rest.restart(); bad = true; note = "Wrong password. Try again."; pass.text = ""; pass.forceActiveFocus(); shake.restart() }
    Connections {
        target: sddm
        function onLoginFailed() { root.failed() }
        function onLoginSucceeded() { giveUp.stop(); leave.start() }
        function onInformationMessage(message) { root.note = message; root.bad = false }
    }
    Timer { id: giveUp; interval: 30000; onTriggered: { root.busy = false; root.note = "No answer. Try again."; pass.forceActiveFocus() } }
    Timer { id: rest; interval: 60000; onTriggered: root.sleepy() }

    // backdrop: sharp when resting, blurred and closer when awake. The lock screen (lock/build.py, lock/clock.py) looks the same, change both
    property alias blurred: blurPic
    Image { id: blurPic; property real zoom: 1.0 + .045*root.k; visible: false; source: "blur.png" }
    Item {
        anchors.fill: parent; scale: 1.0 + .045*root.k
        Image { anchors.fill: parent; source: config.background || "wallpaper.png"; fillMode: Image.PreserveAspectCrop }
        Image { anchors.fill: parent; source: "blur.png"; fillMode: Image.PreserveAspectCrop; opacity: root.k }
    }
    Rectangle { anchors.fill: parent; color: "black"; opacity: .18 + .06*root.k }
    Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 330*root.s; opacity: 1 - root.k; gradient: Gradient { GradientStop { position: 0; color: "transparent" } GradientStop { position: 1; color: Qt.rgba(0,0,0,.6) } } }
    MouseArea { anchors.fill: parent; hoverEnabled: false; onClicked: { if (root.open) root.open = ""; else root.wake(); pass.forceActiveFocus() } }

    Item {
        id: ui; anchors.fill: parent; visible: root.primary; opacity: 0
        NumberAnimation on opacity { from: 0; to: 1; duration: 700; easing.type: Easing.OutCubic }
        NumberAnimation { id: leave; target: ui; property: "opacity"; to: 0; duration: 250 }

        // clock: big and central, then small and out of the way
        Column {
            id: clock; anchors.horizontalCenter: parent.horizontalCenter
            y: (250 - 190*root.k)*root.s; scale: 1 - .52*root.k; transformOrigin: Item.Top; spacing: -4*root.s
            property date now: new Date()
            Timer { interval: 1000; running: true; repeat: true; onTriggered: clock.now = new Date() }
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: Qt.formatTime(clock.now, "h:mm ap").split(" ")[0]; color: "#f7f7f7"; font.family: "Open Sans Light"; font.weight: Font.Light; font.pixelSize: 208*root.s; font.letterSpacing: -4*root.s; style: Text.Raised; styleColor: Qt.rgba(0,0,0,.35); renderType: Text.QtRendering }
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: clock.now.toLocaleDateString(Qt.locale(), "dddd, MMMM d"); color: Qt.rgba(1,1,1,.82); font.family: "Open Sans"; font.pixelSize: 32*root.s; style: Text.Raised; styleColor: Qt.rgba(0,0,0,.35); renderType: Text.QtRendering }
        }
        Text {
            id: hint; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - 150*root.s; text: "Press any key"; color: "white"; opacity: (1 - root.k)*glow; property real glow: .9; style: Text.Raised; styleColor: Qt.rgba(0,0,0,.35);
            font.family: "Open Sans"; font.pixelSize: 16*root.s
            SequentialAnimation on glow { loops: Animation.Infinite; running: !root.awake; NumberAnimation { to: .5; duration: 1600; easing.type: Easing.InOutSine } NumberAnimation { to: .95; duration: 1600; easing.type: Easing.InOutSine } }
        }

        // sign-in
        Item {
            id: sign; width: 380*root.s; height: 420*root.s; opacity: root.k; enabled: true
            property real dx: 0
            x: (parent.width - width)/2 + dx; y: (360 + 70*(1 - root.k))*root.s
            SequentialAnimation { id: shake
                NumberAnimation { target: sign; property: "dx"; to: -12*root.s; duration: 45 }
                NumberAnimation { target: sign; property: "dx"; to: 10*root.s; duration: 70 }
                NumberAnimation { target: sign; property: "dx"; to: -6*root.s; duration: 70 }
                NumberAnimation { target: sign; property: "dx"; to: 0; duration: 60 } }

            Item {
                id: face; width: 156*root.s; height: width; anchors.horizontalCenter: parent.horizontalCenter
                Rectangle { anchors.fill: parent; radius: width/2; color: Qt.rgba(1,1,1,.06) }
                Image { anchors.centerIn: parent; width: 116*root.s; height: width; source: root.who ? "faces/" + root.who.login + ".png" : "avatar.png"; onStatusChanged: if (status === Image.Error) source = "avatar.png"; sourceSize: Qt.size(256, 256); mipmap: true }
                Shape {   // still ring at rest, turning arc while signing in
                    anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
                    RotationAnimation on rotation { from: 0; to: 360; duration: 900; loops: Animation.Infinite; running: root.busy }
                    ShapePath { strokeColor: root.bad ? "#ff6b6b" : root.accent; strokeWidth: 3*root.s; fillColor: "transparent"; capStyle: ShapePath.RoundCap
                        PathAngleArc { centerX: face.width/2; centerY: face.height/2; radiusX: face.width/2 - 2*root.s; radiusY: radiusX; startAngle: -90; sweepAngle: root.busy ? 90 : 360; Behavior on sweepAngle { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } } } }
                }
            }
            Text {
                id: title; visible: !!root.who; anchors { top: face.bottom; topMargin: 20*root.s; left: parent.left; right: parent.right } horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
                text: root.who ? (root.who.real.replace(/,+$/, "") || root.who.login) : ""; color: "#f7f7f7"; font.family: "Open Sans"; font.weight: Font.DemiBold; font.pixelSize: 28*root.s
            }
            Text {
                anchors { top: title.bottom; topMargin: 2*root.s; horizontalCenter: parent.horizontalCenter } visible: users.count > 1; text: "Switch user"; color: sw.containsMouse ? "white" : Qt.rgba(1,1,1,.65); font.family: "Open Sans"; font.pixelSize: 13*root.s
                MouseArea { id: sw; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { root.user = (root.user + 1) % users.count; pass.text = ""; root.note = ""; root.bad = false; root.wake(); pass.forceActiveFocus() } }
            }
            Rectangle {
                visible: !root.who; radius: height/2; color: Qt.rgba(1,1,1,.10); border.width: 1; border.color: Qt.rgba(1,1,1,.14); width: parent.width; height: 50*root.s; anchors.top: face.bottom; anchors.topMargin: 14*root.s
                TextInput { id: name; anchors.fill: parent; anchors.leftMargin: 22*root.s; verticalAlignment: TextInput.AlignVCenter; color: "#f7f7f7"; font.family: "Open Sans"; font.pixelSize: 15*root.s; clip: true; KeyNavigation.tab: pass; onAccepted: pass.forceActiveFocus(); onTextEdited: root.wake()
                    Text { visible: !name.text; anchors.verticalCenter: parent.verticalCenter; text: "Username"; color: Qt.rgba(1,1,1,.55); font: name.font } }
            }

            Item {
                id: field; width: parent.width; height: 52*root.s; anchors.top: face.bottom; anchors.topMargin: 84*root.s
                Rectangle { anchors.fill: parent; radius: height/2; color: Qt.rgba(1,1,1,.10); border.width: 1; border.color: Qt.rgba(1,1,1,.14) }
                Rectangle { anchors.fill: parent; radius: height/2; color: "transparent"; border.width: 1.5*root.s; border.color: root.bad ? "#ff6b6b" : pass.activeFocus ? root.accent : "transparent"; Behavior on border.color { ColorAnimation { duration: 160 } } }
                TextInput {
                    id: pass; anchors { left: parent.left; right: eye.left; top: parent.top; bottom: parent.bottom; leftMargin: 22*root.s; rightMargin: 8*root.s }
                    verticalAlignment: TextInput.AlignVCenter; clip: true; focus: true; readOnly: root.busy; selectByMouse: true; activeFocusOnTab: true
                    echoMode: eye.shown ? TextInput.Normal : TextInput.Password; passwordCharacter: "●"
                    color: "#f7f7f7"; selectionColor: root.accent; font.family: "Open Sans"
                    font.pixelSize: (echoMode === TextInput.Password && text ? 13 : 16)*root.s; font.letterSpacing: echoMode === TextInput.Password && text ? 3*root.s : 0
                    onAccepted: if (root.awake) root.go(); else root.wake()
                    onTextEdited: { root.note = ""; root.bad = false; root.wake() }
                    Keys.onPressed: (e) => { if (e.key === Qt.Key_Escape) { if (root.open) root.open = ""; else root.sleepy(); e.accepted = true } else if (!root.awake) { root.wake(); if (e.key === Qt.Key_Space || e.key === Qt.Key_Tab) e.accepted = true } }
                    cursorDelegate: Rectangle { width: 1.5*root.s; color: root.accent; visible: pass.activeFocus && root.awake && !root.busy
                        SequentialAnimation on opacity { loops: Animation.Infinite; running: true; PauseAnimation { duration: 500 } NumberAnimation { to: 0; duration: 100 } PauseAnimation { duration: 400 } NumberAnimation { to: 1; duration: 100 } } }
                    Text { visible: !pass.text; anchors.verticalCenter: parent.verticalCenter; x: 6*root.s; text: "Password"; color: Qt.rgba(1,1,1,.55); font.family: "Open Sans"; font.pixelSize: 16*root.s }
                }
                IconButton { id: eye; property bool shown: false; visible: !root.busy; opacity: pass.text ? 1 : 0; enabled: !!pass.text; activeFocusOnTab: enabled; s: root.s; radius: height/2; icon: shown ? "hide" : "show"; tip: shown ? "Hide password" : "Show password"; anchors { right: enter.left; rightMargin: 4*root.s; verticalCenter: parent.verticalCenter } onClicked: { shown = !shown; pass.forceActiveFocus() } Behavior on opacity { NumberAnimation { duration: 140 } } }
                Rectangle {
                    id: enter; width: 40*root.s; height: width; radius: width/2; anchors { right: parent.right; rightMargin: 6*root.s; verticalCenter: parent.verticalCenter }
                    color: pass.text && !root.busy ? (ea.containsMouse ? Qt.lighter(root.accent, 1.12) : root.accent) : Qt.rgba(1,1,1,.14); Behavior on color { ColorAnimation { duration: 160 } }
                    Image { anchors.centerIn: parent; source: pass.text && !root.busy ? "icons/go.svg" : "icons/go-light.svg"; width: 19*root.s; height: width; sourceSize: Qt.size(width*2, width*2) }
                    MouseArea { id: ea; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.go() }
                    Accessible.role: Accessible.Button; Accessible.name: "Sign in"
                }
            }
            Text {
                anchors { top: field.bottom; topMargin: 14*root.s; left: parent.left; right: parent.right } horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; font.family: "Open Sans"; font.pixelSize: 14*root.s
                text: root.busy ? "Signing in…" : root.note || (keyboard.capsLock ? "Caps Lock is on" : ""); color: root.bad ? "#ff9a9a" : Qt.rgba(1,1,1,.85)
            }
        }

        // bottom strips, same as the desktop. They wait below the edge until you wake it
        Item {
            id: strips; anchors.fill: parent; opacity: root.k; transform: Translate { y: 60*root.s*(1 - root.k) } visible: opacity > .01
            Glass {
                scene: root; radius: 16*root.s; height: 46*root.s; width: row.width + 26*root.s; x: 8*root.s; y: parent.height - height - 8*root.s
                Rectangle { anchors.fill: parent; radius: 16*root.s; color: sa.containsMouse || root.open === "session" ? Qt.rgba(1,1,1,.09) : "transparent" }
                Row { id: row; anchors.centerIn: parent; spacing: 10*root.s
                    Image { source: "logo.png"; width: 26*root.s; height: width; mipmap: true; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: sessions.count > root.session ? sessions.objectAt(root.session).title : ""; color: "#f2f2f2"; font.family: "Open Sans"; font.pixelSize: 13*root.s; anchors.verticalCenter: parent.verticalCenter } }
                MouseArea { id: sa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { root.wake(); root.open = root.open === "session" ? "" : "session" } }
            }
            Glass {
                scene: root; radius: 16*root.s; height: 46*root.s; width: pw.width + 12*root.s; x: parent.width - width - 8*root.s; y: parent.height - height - 8*root.s
                Row { id: pw; anchors.centerIn: parent; spacing: 4*root.s
                    IconButton { s: root.s; icon: "keyboard"; tip: "Keyboard"; visible: kb.status === Loader.Ready; onClicked: { root.wake(); root.open = ""; kb.on = !kb.on; pass.forceActiveFocus() } }
                    IconButton { s: root.s; icon: "power"; tip: root.open === "power" ? "" : "Power"; onClicked: { root.wake(); kb.on = false; root.open = root.open === "power" ? "" : "power" } } }
            }
        }
        Glass {
            id: menu; scene: root; tint: .42; radius: 16*root.s; width: 260*root.s; height: list.height + 16*root.s; x: 8*root.s
            property real k: root.open === "session" ? 1 : 0; Behavior on k { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
            opacity: k; visible: k > .01; y: parent.height - height - 62*root.s + 14*root.s*(1 - k)
            Column { id: list; x: 8*root.s; y: 8*root.s; width: parent.width - 16*root.s
                Repeater { model: sessionModel
                    Rectangle { width: list.width; height: 38*root.s; radius: 8*root.s; color: ma.containsMouse ? Qt.rgba(1,1,1,.1) : "transparent"
                        Rectangle { visible: index === root.session; width: 3*root.s; height: 16*root.s; radius: width/2; color: root.accent; anchors.verticalCenter: parent.verticalCenter }
                        Text { x: 14*root.s; width: parent.width - 20*root.s; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: model.name; color: "#f2f2f2"; font.family: "Open Sans"; font.pixelSize: 13*root.s }
                        MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { root.session = index; root.open = ""; pass.forceActiveFocus() } } } } }
        }
        Glass {
            id: pm; scene: root; tint: .42; radius: 18*root.s; width: tiles.width + 20*root.s; height: tiles.height + 20*root.s; x: parent.width - width - 8*root.s
            property real k: root.open === "power" ? 1 : 0; Behavior on k { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
            opacity: k; visible: k > .01; y: parent.height - height - 62*root.s + 14*root.s*(1 - k)
            Row { id: tiles; anchors.centerIn: parent; spacing: 8*root.s
                Tile { s: root.s; icon: "sleep"; label: "Sleep"; visible: sddm.canSuspend; onClicked: { root.sleepy(); sddm.suspend() } }
                Tile { s: root.s; icon: "restart"; label: "Restart"; visible: sddm.canReboot; onClicked: sddm.reboot() }
                Tile { s: root.s; icon: "power"; label: "Shut down"; visible: sddm.canPowerOff; onClicked: sddm.powerOff() } }
        }
        Loader { id: kb; property bool on: false; source: "Keyboard.qml"; width: Math.min(parent.width, 1000*root.s); x: (parent.width - width)/2; y: parent.height - (on && item ? item.height : 0); visible: on; z: 9 }
    }
    Component.onCompleted: pass.forceActiveFocus()
}
