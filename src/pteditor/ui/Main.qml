import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Controls

Window {
    id: root

    width: Math.min(1100, Screen.desktopAvailableWidth - 80)
    height: Math.min(740, Screen.desktopAvailableHeight - 80)
    minimumWidth: Math.min(880, Screen.desktopAvailableWidth - 120)
    minimumHeight: Math.min(600, Screen.desktopAvailableHeight - 120)
    visible: true
    title: root.fileData
           ? (bridge.dirty ? "● " : "") + root.fileData.name + " — PT Editor"
           : qsTr("PT Editor · PNG 元数据查看器")
    color: theme.bg

    Theme { id: theme }

    property var fileData: null
    property var cardModel: null
    property int currentTab: 0
    property string statusText: qsTr("就绪 · 拖入或打开 PNG 开始")
    property bool statusIsError: false
    property bool dragging: false

    // 有未保存修改时，关窗口 / 换文件都要先问一句
    property bool allowClose: false
    property string pendingPath: ""
    property string pendingAction: ""
    property var pendingJump: null      // 检索结果要跳转的位置（等文件载入后再执行）

    function openPath(path) {
        if (!path)
            return
        if (bridge.dirty) {
            pendingAction = "open"
            pendingPath = path
            unsavedDialog.open()
            return
        }
        loadPath(path)
    }

    // 从文件夹检索窗口点了一条结果
    function openSearchHit(path, pathParts, offset, matched) {
        // 就是当前这张卡：不重新读盘，避免丢掉还没保存的修改
        if (root.fileData && root.fileData.path === path && root.cardModel) {
            root.pendingJump = { pathParts: pathParts, offset: offset, matched: matched }
            root.applyJump()
            searchWindow.raise()
            return
        }
        root.pendingJump = { pathParts: pathParts, offset: offset, matched: matched }
        root.openPath(path)
    }

    function applyJump() {
        var jump = root.pendingJump
        root.pendingJump = null
        if (!jump || !root.cardModel)
            return

        var spot = bridge.locate_in_json(jump.pathParts, jump.offset, jump.matched)
        if (!spot.ok) {
            root.currentTab = 3
            root.statusIsError = true
            root.statusText = qsTr("已打开文件，但定位不到这个字段：") + spot.error
            return
        }

        root.currentTab = 3
        jsonTab.jumpToRange(spot.view, spot.text, spot.start, spot.length)
        root.statusIsError = false
        root.statusText = qsTr("已定位到 ") + spot.field
        root.raise()
        root.requestActivate()
    }

    function loadPath(path) {
        statusIsError = false
        statusText = qsTr("正在读取…")
        var result = bridge.load(path)
        if (result.ok) {
            fileData = result
            cardModel = result.card ? result.card : null
            currentTab = result.card ? 0 : 1
            statusText = qsTr("已载入 ") + result.name + " · " + result.chunkCount
                         + qsTr(" 个块 · ") + result.textCount + qsTr(" 个文本块")
            if (result.card)
                statusText += qsTr(" · 角色卡 ") + result.card.versionLabel
            if (result.cardError !== "")
                statusText = qsTr("角色卡解析失败：") + result.cardError
            if (root.pendingJump)
                root.applyJump()
        } else {
            root.pendingJump = null
            statusIsError = true
            statusText = result.error
        }
    }

    // 由未保存对话框调用：save 为真则先覆盖保存（带备份）再继续
    function resolveUnsaved(save) {
        var action = pendingAction
        var target = pendingPath

        // 没有待处理动作时不该保存——否则会在用户没点任何按钮的情况下写盘
        if (action === "") {
            unsavedDialog.close()
            return
        }

        pendingAction = ""
        pendingPath = ""
        unsavedDialog.close()

        if (save) {
            var result = bridge.save_overwrite()
            if (!result.ok) {
                root.pendingJump = null
                statusIsError = true
                statusText = result.error
                return
            }
            root.adoptSaved(result, qsTr("已保存 "))
        }

        if (action === "open")
            loadPath(target)
        else if (action === "quit") {
            allowClose = true
            root.close()
        }
    }

    // 对话框的「取消」：什么都不做，改动留着
    function cancelUnsaved() {
        root.pendingAction = ""
        root.pendingPath = ""
        root.pendingJump = null
        unsavedDialog.close()
    }

    onClosing: function (close) {
        if (allowClose || !bridge.dirty)
            return
        close.accepted = false
        pendingAction = "quit"
        pendingPath = ""
        unsavedDialog.open()
    }

    function revertCard() {
        var result = bridge.reset_card()
        if (result.ok) {
            cardModel = result.card
            statusIsError = false
            statusText = qsTr("已还原为文件中的内容")
        } else {
            statusIsError = true
            statusText = result.error ? qsTr("还原失败：") + result.error : qsTr("还原失败")
        }
    }

    // 保存 / 另存为返回的结果里带完整的文件信息，直接替换即可刷新块列表
    function adoptSaved(result, prefix) {
        if (!result.ok) {
            statusIsError = true
            statusText = result.error
            return
        }
        var keepTab = currentTab
        fileData = result
        cardModel = result.card ? result.card : null
        currentTab = keepTab
        statusIsError = false
        statusText = prefix + result.name
        if (result.backupPath)
            statusText += qsTr(" · 备份 ") + result.backupPath.split(/[\\/]/).pop()
    }

    function saveCopy(path) {
        root.adoptSaved(bridge.save_copy(path), qsTr("已另存为 "))
    }

    function saveOverwrite() {
        root.adoptSaved(bridge.save_overwrite(), qsTr("已保存 "))
    }

    function exportJson(path) {
        var result = bridge.export_json(path)
        statusIsError = !result.ok
        statusText = result.ok ? qsTr("已导出 ") + result.name : result.error
    }

    function importJson(path) {
        var result = bridge.import_json(path, "replace")
        if (!result.ok) {
            statusIsError = true
            statusText = result.error
            return
        }
        cardModel = result.card
        currentTab = 0
        statusIsError = false
        statusText = qsTr("已导入 JSON · 尚未写入文件（Ctrl+S 保存）")
    }

    FileDialog {
        id: fileDialog
        title: qsTr("选择 PNG 文件")
        nameFilters: [qsTr("PNG 图片 (*.png)"), qsTr("所有文件 (*.*)")]
        onAccepted: root.openPath(bridge.path_from_url(selectedFile.toString()))
    }

    FileDialog {
        id: saveDialog
        title: qsTr("另存为")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "png"
        nameFilters: [qsTr("PNG 图片 (*.png)")]
        onAccepted: root.saveCopy(bridge.path_from_url(selectedFile.toString()))
    }

    FileDialog {
        id: exportDialog
        title: qsTr("导出角色卡 JSON")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "json"
        nameFilters: [qsTr("JSON 文件 (*.json)")]
        onAccepted: root.exportJson(bridge.path_from_url(selectedFile.toString()))
    }

    FileDialog {
        id: importDialog
        title: qsTr("导入角色卡 JSON")
        nameFilters: [qsTr("JSON 文件 (*.json)"), qsTr("所有文件 (*.*)")]
        onAccepted: root.importJson(bridge.path_from_url(selectedFile.toString()))
    }

    MessageDialog {
        id: overwriteDialog
        title: qsTr("覆盖原文件？")
        text: qsTr("将写入 ") + (root.fileData ? root.fileData.name : "")
        informativeText: qsTr("会先在同目录生成备份：\n") + bridge.backup_preview()
        buttons: MessageDialog.Ok | MessageDialog.Cancel
        onAccepted: root.saveOverwrite()
    }

    // 关闭窗口 / 换文件时的未保存确认
    Dialog {
        id: unsavedDialog

        width: 470
        modal: true
        closePolicy: Popup.NoAutoClose
        padding: 22
        anchors.centerIn: parent

        background: Rectangle {
            color: theme.bgElevated
            radius: theme.radius
            border.width: 1
            border.color: theme.borderStrong
        }

        contentItem: ColumnLayout {
            spacing: 10

            Text {
                text: root.pendingAction === "quit"
                      ? qsTr("退出前要保存吗？")
                      : qsTr("打开新文件前要保存吗？")
                color: theme.text
                font.pixelSize: 14
                font.bold: true
            }

            Text {
                Layout.fillWidth: true
                text: root.fileData
                      ? qsTr("「") + root.fileData.name + qsTr("」有未保存的修改，直接继续会丢掉这些改动。")
                      : qsTr("当前有未保存的修改。")
                color: theme.textMuted
                font.pixelSize: 11
                wrapMode: Text.WordWrap
            }

            Text {
                Layout.fillWidth: true
                visible: root.pendingAction === "open"
                text: qsTr("将打开：") + (root.pendingPath
                      ? root.pendingPath.split(/[\\/]/).pop() : "")
                color: theme.textDim
                font.pixelSize: 10
                elide: Text.ElideMiddle
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 8
                spacing: 8

                Item { Layout.fillWidth: true }

                AccentButton {
                    objectName: "unsavedCancel"
                    label: qsTr("取消")
                    primary: false
                    onClicked: root.cancelUnsaved()
                }

                AccentButton {
                    label: qsTr("不保存")
                    primary: false
                    onClicked: root.resolveUnsaved(false)
                }

                AccentButton {
                    label: qsTr("保存并继续")
                    onClicked: root.resolveUnsaved(true)
                }
            }
        }
    }

    Shortcut {
        sequence: "Ctrl+S"
        onActivated: {
            if (!root.fileData || !bridge.dirty)
                return
            overwriteDialog.open()
        }
    }

    Shortcut {
        sequence: "Ctrl+Shift+S"
        enabled: root.fileData !== null
        onActivated: saveDialog.open()
    }

    Component.onCompleted: {
        x = Math.round((Screen.desktopAvailableWidth - width) / 2)
        y = Math.round((Screen.desktopAvailableHeight - height) / 2)
        raise()
        requestActivate()
        if (startupPath) {
            root.openPath(startupPath)
            if (startupTab >= 0)
                root.currentTab = startupTab
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // ── 顶栏 ────────────────────────────────────────────
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 58
            color: theme.bgElevated

            Rectangle {
                anchors.bottom: parent.bottom
                width: parent.width
                height: 1
                color: theme.border
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20
                anchors.rightMargin: 16
                spacing: 10

                Rectangle {
                    width: 9
                    height: 9
                    radius: 4.5
                    color: theme.accent
                }

                ColumnLayout {
                    spacing: 1
                    Text {
                        text: "PT EDITOR"
                        color: theme.text
                        font.pixelSize: 13
                        font.bold: true
                        font.letterSpacing: 2.5
                    }
                    Text {
                        text: root.fileData ? root.fileData.name : qsTr("PNG 元数据查看器")
                        color: theme.textDim
                        font.pixelSize: 10
                        elide: Text.ElideMiddle
                        Layout.maximumWidth: 420
                    }
                }

                Item { Layout.fillWidth: true }

                Rectangle {
                    visible: bridge.dirty
                    implicitWidth: dirtyLabel.implicitWidth + 18
                    implicitHeight: 24
                    radius: 6
                    color: "#22f0b429"
                    border.width: 1
                    border.color: theme.accent

                    RowLayout {
                        anchors.centerIn: parent
                        spacing: 5

                        Rectangle {
                            width: 6
                            height: 6
                            radius: 3
                            color: theme.accent
                        }

                        Text {
                            id: dirtyLabel
                            text: qsTr("未保存")
                            color: theme.accent
                            font.pixelSize: 10
                        }
                    }
                }

                AccentButton {
                    visible: bridge.dirty
                    label: qsTr("还原")
                    primary: false
                    onClicked: root.revertCard()
                }

                AccentButton {
                    visible: root.fileData !== null
                    label: qsTr("另存为…")
                    primary: false
                    onClicked: saveDialog.open()
                }

                AccentButton {
                    visible: root.fileData !== null
                    label: qsTr("保存")
                    enabled: bridge.dirty
                    onClicked: overwriteDialog.open()
                }

                AccentButton {
                    label: qsTr("文件夹检索")
                    primary: false
                    onClicked: {
                        searchWindow.show()
                        searchWindow.raise()
                        searchWindow.requestActivate()
                    }
                }

                AccentButton {
                    label: qsTr("打开文件")
                    onClicked: fileDialog.open()
                }
            }
        }

        // ── 主体 ────────────────────────────────────────────
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            EmptyState {
                anchors.fill: parent
                visible: root.fileData === null
                onPickRequested: fileDialog.open()
            }

            RowLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 14
                visible: root.fileData !== null

                InfoPanel {
                    Layout.preferredWidth: 340
                    Layout.fillHeight: true
                    fileData: root.fileData
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 0

                    // 页签
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 38
                        spacing: 6

                        Repeater {
                            model: [
                                { title: qsTr("角色卡"), count: root.cardModel ? 1 : 0 },
                                { title: qsTr("块结构"), count: root.fileData ? root.fileData.chunkCount : 0 },
                                { title: qsTr("文本块"), count: root.fileData ? root.fileData.textCount : 0 },
                                { title: qsTr("原始 JSON"), count: 0 }
                            ]

                            Rectangle {
                                Layout.preferredHeight: 30
                                implicitWidth: labelText.implicitWidth + 28
                                radius: 7
                                visible: index === 0 ? !!root.cardModel
                                                     : (index === 3 ? !!root.cardModel : true)
                                color: root.currentTab === index ? theme.accentSoft : "transparent"
                                border.width: 1
                                border.color: root.currentTab === index ? theme.accent : "transparent"

                                Text {
                                    id: labelText
                                    anchors.centerIn: parent
                                    text: modelData.title + (index === 1 || index === 2 ? "  " + modelData.count : "")
                                    color: root.currentTab === index ? theme.accent : theme.textMuted
                                    font.pixelSize: 11
                                    font.bold: root.currentTab === index
                                }

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.currentTab = index
                                }
                            }
                        }

                        Item { Layout.fillWidth: true }

                        Rectangle {
                            visible: root.fileData !== null && root.fileData.crcErrors > 0
                            implicitWidth: crcLabel.implicitWidth + 18
                            implicitHeight: 22
                            radius: 5
                            color: "#22ef6b73"
                            border.width: 1
                            border.color: theme.danger

                            Text {
                                id: crcLabel
                                anchors.centerIn: parent
                                text: qsTr("CRC 异常 ") + (root.fileData ? root.fileData.crcErrors : 0)
                                color: theme.danger
                                font.pixelSize: 10
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.topMargin: 8
                        radius: theme.radius
                        color: theme.bgElevated
                        border.width: 1
                        border.color: theme.border
                        clip: true

                        CardTab {
                            anchors.fill: parent
                            visible: root.currentTab === 0
                            card: root.cardModel
                            onImportJsonRequested: importDialog.open()
                            onExportJsonRequested: exportDialog.open()
                        }

                        ChunksTab {
                            anchors.fill: parent
                            objectName: "chunksTab"
                            visible: root.currentTab === 1
                            chunks: root.fileData ? root.fileData.chunks : []
                        }

                        TextsTab {
                            anchors.fill: parent
                            visible: root.currentTab === 2
                            texts: root.fileData ? root.fileData.texts : []
                        }

                        JsonTab {
                            id: jsonTab

                            anchors.fill: parent
                            visible: root.currentTab === 3
                        }
                    }
                }
            }

            // 拖拽高亮
            Rectangle {
                anchors.fill: parent
                visible: root.dragging
                color: "#11f0b429"
                border.width: 2
                border.color: theme.accent
                radius: 6

                Text {
                    anchors.centerIn: parent
                    text: qsTr("松开以打开 PNG")
                    color: theme.accent
                    font.pixelSize: 16
                    font.bold: true
                }
            }
        }

        // ── 状态栏 ──────────────────────────────────────────
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 30
            color: theme.bgElevated

            Rectangle {
                anchors.top: parent.top
                width: parent.width
                height: 1
                color: theme.border
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20
                anchors.rightMargin: 20

                Text {
                    Layout.fillWidth: true
                    text: root.statusText
                    color: root.statusIsError ? theme.danger : theme.textMuted
                    font.pixelSize: 11
                    elide: Text.ElideMiddle
                }

                Text {
                    text: "v0.2.0"
                    color: theme.textDim
                    font.pixelSize: 11
                    font.family: theme.monoFamily
                }
            }
        }
    }

    // ── 拖拽接收 ────────────────────────────────────────────
    DropArea {
        anchors.fill: parent
        onEntered: function (drag) {
            if (drag.hasUrls) {
                root.dragging = true
                drag.accept()
            }
        }
        onExited: root.dragging = false
        onDropped: function (drop) {
            root.dragging = false
            if (drop.hasUrls && drop.urls.length > 0)
                root.openPath(bridge.path_from_url(drop.urls[0].toString()))
        }
    }

    // ── 文件夹检索（独立窗口，按需创建）──────────────────────
    SearchWindow {
        id: searchWindow

        objectName: "searchWindow"
        onOpenRequested: function (path, pathParts, offset, matched) {
            root.openSearchHit(path, pathParts, offset, matched)
        }
    }
}
