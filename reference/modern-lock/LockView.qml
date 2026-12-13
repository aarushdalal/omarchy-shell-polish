// SPDX-License-Identifier: MIT
// Visual-only refinement of the existing Modern Lock view; authentication remains in its host service.
import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Effects
import qs.Commons
import qs.Commons as OmarchyPalette

Item {
    id: root
    readonly property string viewRevision: "minimal-stats-live-20261208"
    property string backgroundPath: ""
    property int backgroundVersion: 0
    property bool fingerprintConfigured: false
    property bool fingerprintBusy: false
    property bool authenticatingPassword: false
    property string failureMessage: ""
    property int failedAttempts: 0
    property bool inputEnabled: true
    property bool loadBackground: true
    property string passwordText: ""
    property string userName: ""
    property string timeFormat: "HH:mm"
    property string dateFormat: "dddd, MMMM d"
    property bool reducedMotion: false
    property bool unlocking: false
    property bool unlockedPulse: false
    property bool loadSystemStats: true
    property string statsOverride: ""
    readonly property bool presentationVisible: !!(root.visible && root.Window.window && root.Window.window.visible)
    readonly property bool effectiveReducedMotion: root.reducedMotion || Motion.reducedMotion
    readonly property int entryDurationMs: effectiveReducedMotion ? 1 : Math.max(180, Math.min(340, Motion.entryDuration))
    readonly property int exitDurationMs: effectiveReducedMotion ? 1 : Math.max(180, Math.min(280, Motion.standard + 40))
    readonly property real entryScale: effectiveReducedMotion ? 1.0 : Math.max(0.92, Motion.entryScaleStart)
    readonly property real entryY: effectiveReducedMotion ? 0 : Math.max(-28, Math.min(28, Motion.entryYOffset))
    readonly property real entryX: effectiveReducedMotion ? 0 : (Motion.activePreset === "tokyo" ? -14 : Motion.activePreset === "parallax" ? -8 : 0)
    property date now: new Date()
    Loader {
        id: telemetry
        active: root.loadSystemStats && root.presentationVisible
        source: "LockTelemetry.qml"
    }
    property real fieldBackgroundOpacity: 0.72
    property real backgroundScrimOpacity: 0.22
    property real lockProgress: 0.0
    property real shakeOffset: 0.0
    readonly property real contentOpacity: Math.max(0.0, Math.min(1.0, (lockProgress - 0.08) / 0.92))

    function present() {
        enterAnim.stop()
        exitAnim.stop()
        unlockedPulse = false
        if (visible && !effectiveReducedMotion) {
            lockProgress = 0.0
            enterAnim.start()
        } else {
            lockProgress = 1.0
        }
    }

    function startUnlock() {
        enterAnim.stop()
        exitAnim.stop()
        if (effectiveReducedMotion) {
            lockProgress = 0.0
            unlockAnimationFinished()
            return
        }
        unlockedPulse = true
        exitAnim.start()
    }

    onVisibleChanged: {
        if (visible && !unlocking) root.present()
    }
    onUnlockingChanged: {
        if (unlocking) root.startUnlock()
        else if (visible) root.present()
    }
    onEffectiveReducedMotionChanged: if (effectiveReducedMotion) {
        enterAnim.stop()
        exitAnim.stop()
        shakeAnim.stop()
        shakeOffset = 0.0
        lockProgress = unlocking ? 0.0 : 1.0
    }
    onFailureMessageChanged: {
        if (failureMessage.length > 0 && !effectiveReducedMotion) {
            shakeAnim.restart()
        }
    }

    NumberAnimation {
        id: enterAnim
        target: root
        property: "lockProgress"
        from: 0.0
        to: 1.0
        duration: root.entryDurationMs
        easing.type: Motion.easeExpressive
        easing.overshoot: Math.min(1.10, Motion.springOvershoot)
    }

    SequentialAnimation {
        id: exitAnim
        PauseAnimation { duration: 40 }
        NumberAnimation {
            target: root
            property: "lockProgress"
            to: 0.0
            duration: root.exitDurationMs
            easing.type: Easing.InOutCubic
        }
        ScriptAction {
            script: root.unlockAnimationFinished()
        }
    }

    SequentialAnimation {
        id: shakeAnim
        NumberAnimation { target: root; property: "shakeOffset"; to: 12; duration: 35; easing.type: Easing.OutQuad }
        NumberAnimation { target: root; property: "shakeOffset"; to: -10; duration: 35; easing.type: Easing.OutQuad }
        NumberAnimation { target: root; property: "shakeOffset"; to: 7; duration: 35; easing.type: Easing.OutQuad }
        NumberAnimation { target: root; property: "shakeOffset"; to: -4; duration: 35; easing.type: Easing.OutQuad }
        NumberAnimation { target: root; property: "shakeOffset"; to: 0; duration: 35; easing.type: Easing.OutQuad }
    }

    signal submitPassword(string password)
    signal passwordTextEdited(string password)
    signal clearFailureRequested()
    signal wakeRequested()
    signal sleepRequested()
    signal shutdownRequested()
    signal rebootRequested()
    signal suspendRequested()
    signal unlockAnimationFinished()

    function fileUrl(path) {
        return path ? "file://" + String(path).split("/").map(encodeURIComponent).join("/") + "?v=" + backgroundVersion : "";
    }
    function forcePasswordFocus() { password.forceActiveFocus(); }
    Component.onCompleted: { root.present(); if (inputEnabled) Qt.callLater(forcePasswordFocus) }
    onInputEnabledChanged: if (inputEnabled) Qt.callLater(forcePasswordFocus)
    onPasswordTextChanged: if (password.text !== passwordText) password.text = passwordText
    Timer { interval: 1000; repeat: true; running: root.presentationVisible; triggeredOnStart: true; onTriggered: root.now = new Date() }

    Rectangle {
        anchors.fill: parent
        color: OmarchyPalette.Color.background
        visible: wallpaper.status !== Image.Ready
    }
    Item {
        id: wallpaperLayer
        anchors.fill: parent
        opacity: 1.0
        scale: root.effectiveReducedMotion ? 1.0 : (1.015 - 0.015 * root.lockProgress)

        Image {
            id: wallpaper
            anchors.fill: parent
            source: root.loadBackground ? root.fileUrl(root.backgroundPath) : ""
            fillMode: Image.PreserveAspectCrop
            sourceSize.width: 1280
            asynchronous: false
            cache: true
            layer.enabled: status === Image.Ready
            layer.effect: MultiEffect {
                autoPaddingEnabled: false
                blurEnabled: true
                blur: root.lockProgress
                blurMax: 10
                blurMultiplier: 1
            }
        }
    }
    Rectangle {
        anchors.fill: parent
        color: Qt.alpha(OmarchyPalette.Color.background, root.backgroundScrimOpacity * root.lockProgress)
    }
    MouseArea {
        anchors.fill: parent
        hoverEnabled: root.inputEnabled
        onPositionChanged: root.wakeRequested()
        onClicked: { root.wakeRequested(); root.forcePasswordFocus(); }
    }
    Column {
        width: Math.min(360, root.width - 48)
        anchors.centerIn: parent
        spacing: root.height < 480 ? 14 : 22
        opacity: root.contentOpacity
        scale: root.effectiveReducedMotion ? 1.0 : (root.unlocking ? (1.0 - 0.055 * (1.0 - root.lockProgress)) : (root.entryScale + (1.0 - root.entryScale) * root.lockProgress))
        transform: Translate {
            x: (root.unlocking ? 0 : (1.0 - root.lockProgress) * root.entryX) + root.shakeOffset
            y: root.effectiveReducedMotion ? 0 : (root.unlocking ? ((1.0 - root.lockProgress) * -16) : ((1.0 - root.lockProgress) * root.entryY))
        }
        Column {
            width: parent.width
            spacing: root.height < 480 ? 6 : 10
            Text {
                width: parent.width
                text: Qt.formatDateTime(root.now, root.timeFormat)
                color: OmarchyPalette.Color.foreground
                font.family: "Noto Sans Light"; font.letterSpacing: -1.8; font.pixelSize: Math.min(86, root.height * .13)
                horizontalAlignment: Text.AlignHCenter
                style: Text.Outline; styleColor: Qt.alpha(OmarchyPalette.Color.background, .45)
            }
            Text {
                objectName: "lock-date"
                width: parent.width; text: Qt.formatDateTime(root.now, root.dateFormat)
                textFormat: Text.PlainText; horizontalAlignment: Text.AlignHCenter
                color: Qt.alpha(OmarchyPalette.Color.foreground, .64)
                font.family: "Noto Sans"; font.pixelSize: 12
            }
            Text {
                objectName: "lock-system-stats"
                width: parent.width
                text: root.statsOverride || (telemetry.item ? telemetry.item.summary : "CPU —   ·   RAM —   ·   Power —")
                textFormat: Text.PlainText; horizontalAlignment: Text.AlignHCenter
                color: Qt.alpha(OmarchyPalette.Color.foreground, .56)
                font.family: "Noto Sans"; font.pixelSize: 11
                wrapMode: Text.WordWrap
                Accessible.name: "System status: " + text
            }
        }
        TextField {
            id: password; objectName: "passwordField"
            width: parent.width; height: 54
            text: root.passwordText; echoMode: TextInput.Password; passwordCharacter: "●"
            color: OmarchyPalette.Color.lock.text
            placeholderText: ""
            placeholderTextColor: OmarchyPalette.Color.lock.placeholder
            font.family: "Noto Sans"; font.pixelSize: 16
            leftPadding: 18; rightPadding: 18
            horizontalAlignment: TextInput.AlignHCenter
            cursorVisible: activeFocus && length > 0
            readOnly: !root.inputEnabled || root.authenticatingPassword
            maximumLength: 1024; selectByMouse: true
            selectionColor: OmarchyPalette.Color.lock.selection
            Accessible.name: "Password. Enter with an empty field to use fingerprint."
            background: Rectangle {
                radius: 13
                color: Qt.alpha(OmarchyPalette.Color.background, Math.max(0, Math.min(1, root.fieldBackgroundOpacity)))
                border.width: 1
                border.color: root.unlockedPulse ? OmarchyPalette.Color.accent : (root.failureMessage ? OmarchyPalette.Color.lock.borderError : password.activeFocus ? OmarchyPalette.Color.lock.borderActive : OmarchyPalette.Color.lock.border)
                Behavior on border.color { enabled: root.visible && !root.effectiveReducedMotion; ColorAnimation { duration: 120 } }
                Rectangle {
                    anchors.fill: parent; anchors.margins: 1
                    radius: 12; color: "transparent"; border.width: 1
                    border.color: Qt.alpha(OmarchyPalette.Color.foreground, .045)
                }
            }
            Text {
                anchors.fill: parent
                visible: password.length === 0
                text: root.authenticatingPassword ? "Checking…" : "Password"
                color: OmarchyPalette.Color.lock.placeholder
                font: password.font
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            onTextChanged: {
                if (text !== root.passwordText && root.inputEnabled) {
                    root.passwordTextEdited(text); root.clearFailureRequested(); root.wakeRequested();
                }
            }
            onAccepted: {
                if (root.inputEnabled && !root.authenticatingPassword) {
                    root.wakeRequested(); root.submitPassword(text);
                }
            }
            Keys.onEscapePressed: {
                if (root.inputEnabled && !root.authenticatingPassword) root.passwordTextEdited("");
            }
            Keys.onPressed: root.wakeRequested()
        }
        Text {
            width: parent.width
            visible: text.length > 0
            text: root.failureMessage || (root.fingerprintBusy ? "Touch the fingerprint reader" : "")
            textFormat: Text.PlainText
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            color: root.failureMessage ? OmarchyPalette.Color.lock.textError : OmarchyPalette.Color.foreground
            font.family: "Noto Sans"; font.pixelSize: 12
            style: Text.Outline; styleColor: Qt.alpha(OmarchyPalette.Color.background, .5)
        }
    }
}
