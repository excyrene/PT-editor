import QtQuick
import QtQuick.Window
import QtQuick.Layouts
import QtQuick.Controls
import QtQuick.Dialogs

// 文件夹检索：独立窗口。主窗口不打开任何卡片也能用。
Window {
    id: window

    // 由主窗口写入/读取
    property string folder: ""
    property bool recursive: true
    property bool includeBackups: false
    property bool caseSensitive: false
    property bool sortByHits: true

    onSortByHitsChanged: window.rebuildRows()

    // 运行状态
    property int scanned: 0
    property int totalFiles: 0
    property string statusText: qsTr("选择文件夹，输入关键词，回车")
    property bool statusIsError: false
    property var summary: null
    property bool hasResult: false

    signal openRequested(string path, var pathParts, int offset, string matched)

    width: 1020
    height: 700
    minimumWidth: 800
    minimumHeight: 500
    title: qsTr("文件夹检索 — PT Editor")
    color: theme.bg

    Theme { id: theme }

    function beginSearch() {
        if (search.running)
            return
        var keyword = keywordField.text.trim()
        if (window.folder.length === 0) {
            window.statusIsError = true
            window.statusText = qsTr("先选择一个文件夹")
            return
        }
        if (keyword.length === 0) {
            window.statusIsError = true
            window.statusText = qsTr("先输入要查的词")
            keywordField.forceActiveFocus()
            return
        }

        window.statusIsError = false
        window.hasResult = false
        window.scanned = 0
        window.totalFiles = 0
        window.statusText = qsTr("正在扫描…")
        rowsModel.clear()
        search.start(window.folder, keyword, window.recursive,
                     window.caseSensitive, window.includeBackups)
    }

    function applyReport(data) {
        window.summary = data
        window.hasResult = true
        window.scanned = data.files
        window.totalFiles = data.files
        window.rebuildRows()

        var parts = []
        if (data.reused)
            parts.push(qsTr("缓存"))
        parts.push(data.files + qsTr(" 个 PNG"))
        parts.push(data.cards + qsTr(" 张卡"))
        if (data.failed > 0)
            parts.push(data.failed + qsTr(" 个读取失败"))
        if (data.cancelled)
            parts.push(qsTr("已取消"))
        parts.push(qsTr("命中 ") + data.hits + qsTr(" 处 · ")
                   + data.matchedFiles + qsTr(" 张卡"))
        if (data.rowsTruncated)
            parts.push(qsTr("列表已截断"))
        parts.push(data.elapsed < 0.1 ? qsTr("不到 0.1 秒") : data.elapsed + qsTr(" 秒"))

        window.statusText = parts.join(" · ")
        window.statusIsError = false
    }

    // 点分组标题 → 打开该卡的第一个命中；点明细 → 打开该条命中。
    // 路径用 JSON 字符串存：ListModel 会把数组角色转成奇怪的对象，解析回来最稳。
    function activateRow(row) {
        if (!row)
            return
        var raw = row.kind === "group" ? row.firstPathPartsJson : row.pathPartsJson
        var offset = row.kind === "group" ? row.firstOffset : row.offset
        var matched = row.kind === "group" ? row.firstMatched : row.matched
        if (!raw)
            return
        var parts = JSON.parse(raw)
        if (parts && parts.length > 0)
            window.openRequested(row.path, parts, offset, matched)
    }

    // 按「命中数」或「文件名」重排；分组标题和明细一起重建
    function rebuildRows() {
        rowsModel.clear()
        var groups = window.summary && window.summary.groups ? window.summary.groups : []
        var ordered = groups.slice()

        if (window.sortByHits) {
            ordered.sort(function (a, b) {
                if (b.count !== a.count)
                    return b.count - a.count
                var an = (a.folder + "/" + a.name).toLowerCase()
                var bn = (b.folder + "/" + b.name).toLowerCase()
                return an < bn ? -1 : (an > bn ? 1 : 0)
            })
        } else {
            ordered.sort(function (a, b) {
                var an = (a.folder + "/" + a.name).toLowerCase()
                var bn = (b.folder + "/" + b.name).toLowerCase()
                return an < bn ? -1 : (an > bn ? 1 : 0)
            })
        }

        for (var i = 0; i < ordered.length; i++) {
            var group = ordered[i]
            var firstHit = group.hits.length > 0 ? group.hits[0] : null
            rowsModel.append({
                "kind": "group",
                "path": group.path,
                "name": group.name,
                "folder": group.folder,
                "cardName": group.cardName,
                "version": group.version,
                "count": group.count,
                "shown": group.shown,
                "partial": group.partial,
                "firstPathPartsJson": firstHit ? JSON.stringify(firstHit.pathParts) : "",
                "firstOffset": firstHit ? firstHit.offset : 0,
                "firstMatched": firstHit ? firstHit.matched : ""
            })
            for (var j = 0; j < group.hits.length; j++) {
                var hit = group.hits[j]
                rowsModel.append({
                    "kind": "hit",
                    "path": group.path,
                    "name": group.name,
                    "folder": group.folder,
                    "cardName": group.cardName,
                    "version": group.version,
                    "field": hit.field,
                    "contextHtml": hit.contextHtml,
                    "offset": hit.offset,
                    "pathPartsJson": JSON.stringify(hit.pathParts),
                    "matched": hit.matched
                })
            }
        }
    }

    FolderDialog {
        id: folderDialog
        title: qsTr("选择角色卡文件夹")
        onAccepted: {
            window.folder = bridge.path_from_url(selectedFolder.toString())
            search.forget()
            window.hasResult = false
            window.summary = null
            rowsModel.clear()
            window.statusText = qsTr("已选文件夹，输入关键词后回车")
            window.statusIsError = false
            keywordField.forceActiveFocus()
        }
    }

    Connections {
        target: search

        function onProgress(done, total) {
            window.scanned = done
            window.totalFiles = total
            window.statusText = qsTr("正在扫描… ") + done + " / " + total
        }

        function onFinished(data) {
            window.applyReport(data)
        }

        function onFailed(message) {
            window.statusIsError = true
            window.statusText = qsTr("检索失败：") + message.split("\n")[0]
        }
    }

    Shortcut {
        sequence: "Ctrl+F"
        onActivated: {
            keywordField.forceActiveFocus()
            keywordField.selectAll()
        }
    }

    ListModel {
        id: rowsModel

        objectName: "searchRows"
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // ── 搜索栏 ────────────────────────────────────────
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 74
            color: theme.bgElevated

            Rectangle {
                anchors.bottom: parent.bottom
                width: parent.width
                height: 1
                color: theme.border
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.leftMargin: 18
                anchors.rightMargin: 18
                anchors.topMargin: 12
                anchors.bottomMargin: 10
                spacing: 8

                // 第一行：文件夹
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Text {
                        text: qsTr("文件夹")
                        color: theme.textDim
                        font.pixelSize: 11
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 26
                        radius: 6
                        color: theme.bg
                        border.width: 1
                        border.color: theme.border

                        Text {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10
                            verticalAlignment: Text.AlignVCenter
                            text: window.folder.length > 0 ? window.folder
                                                           : qsTr("还没有选择文件夹")
                            color: window.folder.length > 0 ? theme.text : theme.textDim
                            font.pixelSize: 11
                            elide: Text.ElideMiddle
                        }
                    }

                    AccentButton {
                        objectName: "searchPickFolder"
                        label: qsTr("选择…")
                        primary: false
                        implicitWidth: 72
                        implicitHeight: 26
                        onClicked: folderDialog.open()
                    }

                    Chip {
                        objectName: "searchRecursive"
                        label: qsTr("含子文件夹")
                        checked: window.recursive
                        onToggled: window.recursive = checked
                    }

                    Chip {
                        objectName: "searchBackups"
                        label: qsTr("含备份副本")
                        checked: window.includeBackups
                        onToggled: window.includeBackups = checked
                    }

                    Chip {
                        objectName: "searchSortByHits"
                        label: qsTr("按命中数排序")
                        checked: window.sortByHits
                        onToggled: {
                            window.sortByHits = checked
                            window.rebuildRows()
                        }
                    }
                }

                // 第二行：关键词
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Text {
                        text: qsTr("关键词")
                        color: theme.textDim
                        font.pixelSize: 11
                    }

                    TextField {
                        id: keywordField

                        objectName: "searchKeyword"
                        Layout.fillWidth: true
                        implicitHeight: 28
                        placeholderText: qsTr("比如：高跟鞋、某个口头禅、某位作者")
                        placeholderTextColor: theme.textDim
                        color: theme.text
                        font.pixelSize: 12
                        selectByMouse: true
                        leftPadding: 10
                        rightPadding: 10
                        verticalAlignment: TextInput.AlignVCenter
                        onAccepted: window.beginSearch()

                        background: Rectangle {
                            radius: 6
                            color: theme.bg
                            border.width: 1
                            border.color: keywordField.activeFocus ? theme.accent : theme.border
                        }

                        Keys.onEscapePressed: function (event) {
                            if (search.running)
                                search.cancel()
                            event.accepted = true
                        }
                    }

                    AccentButton {
                        objectName: "searchStart"
                        label: qsTr("搜索")
                        implicitWidth: 84
                        implicitHeight: 28
                        enabled: !search.running
                        onClicked: window.beginSearch()
                    }

                    AccentButton {
                        objectName: "searchCancel"
                        label: qsTr("取消")
                        primary: false
                        implicitWidth: 72
                        implicitHeight: 28
                        enabled: search.running
                        onClicked: search.cancel()
                    }
                }
            }
        }

        // ── 进度 / 状态 ───────────────────────────────────
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 34
            color: theme.bgSunken

            Rectangle {
                anchors.bottom: parent.bottom
                width: parent.width
                height: 1
                color: theme.border
            }

            Rectangle {
                anchors.left: parent.left
                anchors.bottom: parent.bottom
                height: 2
                width: window.totalFiles > 0
                       ? parent.width * (window.scanned / window.totalFiles)
                       : 0
                color: theme.accent
                visible: search.running || window.totalFiles > 0
                opacity: search.running ? 1 : 0

                Behavior on width { NumberAnimation { duration: 120 } }
            }

            Text {
                anchors.fill: parent
                anchors.leftMargin: 18
                anchors.rightMargin: 18
                verticalAlignment: Text.AlignVCenter
                text: window.statusText
                color: window.statusIsError ? theme.danger : theme.textMuted
                font.pixelSize: 11
                elide: Text.ElideRight
            }
        }

        // ── 结果 ──────────────────────────────────────────
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            // 列标题
            Rectangle {
                id: header

                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                height: 28
                color: theme.bgElevated
                visible: rowsModel.count > 0

                Row {
                    anchors.fill: parent
                    anchors.leftMargin: 18
                    anchors.rightMargin: 18
                    spacing: 12

                    Text {
                        width: 230
                        text: qsTr("文件")
                        color: theme.textDim
                        font.pixelSize: 10
                    }

                    Text {
                        width: 210
                        text: qsTr("字段")
                        color: theme.textDim
                        font.pixelSize: 10
                    }

                    Text {
                        width: parent.width - 230 - 210 - 24
                        text: qsTr("命中上下文")
                        color: theme.textDim
                        font.pixelSize: 10
                    }
                }
            }

            ListView {
                id: resultList

                objectName: "searchResults"
                anchors.top: header.visible ? header.bottom : parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.leftMargin: 6
                anchors.rightMargin: 6
                clip: true
                model: rowsModel
                spacing: 1
                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: AppScrollBar {}

                delegate: Item {
                    id: row

                    required property var modelData
                    required property int index

                    readonly property bool isGroup: modelData.kind === "group"

                    width: resultList.width
                    height: isGroup ? 34 : 50

                    Rectangle {
                        anchors.fill: parent
                        radius: 6
                        color: row.isGroup
                               ? theme.bgSunken
                               : (rowMouse.containsMouse ? theme.bgHover : "transparent")

                        Rectangle {
                            visible: row.isGroup
                            width: 3
                            height: parent.height - 12
                            x: 0
                            y: 6
                            radius: 1.5
                            color: theme.accent
                        }
                    }

                    MouseArea {
                        id: rowMouse

                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: window.activateRow(row.modelData)
                    }

                    // ── 分组标题：卡名 · N 处 · 文件名 ──────────
                    Item {
                        visible: row.isGroup
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 12

                        Text {
                            id: groupName

                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter
                            width: Math.min(implicitWidth, 260)
                            text: row.modelData.cardName.length > 0
                                  ? row.modelData.cardName : row.modelData.name
                            color: theme.text
                            font.pixelSize: 12
                            font.bold: true
                            elide: Text.ElideRight
                        }

                        Text {
                            id: groupCount

                            anchors.left: groupName.right
                            anchors.leftMargin: 10
                            anchors.verticalCenter: parent.verticalCenter
                            text: row.modelData.count + qsTr(" 处")
                            color: theme.accent
                            font.pixelSize: 11
                            font.bold: true
                        }

                        Text {
                            id: groupPartial

                            anchors.left: groupCount.right
                            anchors.leftMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            text: row.modelData.partial
                                  ? qsTr("（只列出前 ") + row.modelData.shown + qsTr(" 处）") : ""
                            color: theme.textDim
                            font.pixelSize: 9
                        }

                        Text {
                            anchors.left: groupPartial.right
                            anchors.leftMargin: 10
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            text: row.modelData.name
                            color: theme.textDim
                            font.pixelSize: 9
                            elide: Text.ElideMiddle
                            horizontalAlignment: Text.AlignRight
                        }
                    }

                    // ── 命中明细 ───────────────────────────────
                    Row {
                        visible: !row.isGroup
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 12
                        spacing: 12

                        // 文件
                        Column {
                            width: 230
                            y: (parent.height - height) / 2

                            Text {
                                width: parent.width
                                text: row.modelData.cardName.length > 0
                                      ? row.modelData.cardName : row.modelData.name
                                color: theme.text
                                font.pixelSize: 12
                                elide: Text.ElideRight
                            }

                            Text {
                                width: parent.width
                                text: row.modelData.name
                                color: theme.textDim
                                font.pixelSize: 9
                                elide: Text.ElideMiddle
                            }
                        }

                        // 字段
                        Column {
                            width: 210
                            y: (parent.height - height) / 2

                            Text {
                                width: parent.width
                                text: row.modelData.field.replace(/^data\./, "")
                                color: theme.accentAlt
                                font.pixelSize: 10
                                font.family: theme.monoFamily
                                elide: Text.ElideMiddle
                            }

                            Text {
                                text: row.modelData.version
                                color: theme.textDim
                                font.pixelSize: 9
                            }
                        }

                        // 上下文（命中词在 Python 侧就拼好了富文本，这里只负责显示）
                        Text {
                            width: parent.width - 230 - 210 - 24
                            y: (parent.height - height) / 2
                            text: row.modelData.contextHtml
                            textFormat: Text.StyledText
                            color: theme.textMuted
                            font.pixelSize: 11
                            elide: Text.ElideRight
                            maximumLineCount: 1
                        }
                    }

                    Rectangle {
                        visible: !row.isGroup
                        anchors.bottom: parent.bottom
                        width: parent.width
                        height: 1
                        color: theme.border
                        opacity: 0.5
                    }
                }
            }

            // 空状态
            ColumnLayout {
                anchors.centerIn: parent
                spacing: 6
                visible: rowsModel.count === 0

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: {
                        if (search.running)
                            return qsTr("正在扫描…")
                        if (!window.hasResult)
                            return qsTr("选好文件夹，输入关键词")
                        if (window.summary && window.summary.hits === 0)
                            return qsTr("没有找到「") + (window.summary ? window.summary.keyword : "") + qsTr("」")
                        return qsTr("没有结果")
                    }
                    color: theme.textMuted
                    font.pixelSize: 13
                }

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    visible: window.hasResult && window.summary && window.summary.hits === 0
                    text: qsTr("换个词试试，或者勾上「含子文件夹」「含备份副本」")
                    color: theme.textDim
                    font.pixelSize: 10
                }
            }
        }
    }
}
