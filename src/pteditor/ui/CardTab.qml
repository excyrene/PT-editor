import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

Item {
    id: tab

    property var card: null

    signal importJsonRequested()
    signal exportJsonRequested()

    Theme { id: theme }

    function field(key) {
        if (!tab.card)
            return ""
        var value = tab.card[key]
        return value === undefined || value === null ? "" : value
    }

    function metaText() {
        if (!tab.card)
            return ""
        var parts = []
        if (tab.card.nickname)
            parts.push(qsTr("昵称 ") + tab.card.nickname)
        if (tab.card.creator)
            parts.push(qsTr("作者 ") + tab.card.creator)
        if (tab.card.characterVersion)
            parts.push(qsTr("版本 ") + tab.card.characterVersion)
        parts.push(qsTr("来源块 ") + tab.card.keyword)
        return parts.join(" · ")
    }

    function applyField(key, text) {
        if (!tab.card)
            return
        tab.card[key] = text
        bridge.set_field(key, text)
    }

    Flickable {
        id: flick

        anchors.fill: parent
        visible: !!tab.card
        contentWidth: width
        contentHeight: column.implicitHeight + 28
        clip: true
        boundsBehavior: Flickable.StopAtBounds

        ScrollBar.vertical: AppScrollBar {}

        ColumnLayout {
            id: column

            x: 16
            y: 14
            width: flick.width - 32
            spacing: 14

            // ── 标题 ──────────────────────────────────────
            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Rectangle {
                    implicitWidth: versionLabel.implicitWidth + 14
                    implicitHeight: 20
                    radius: 5
                    color: theme.accentSoft
                    border.width: 1
                    border.color: theme.accent

                    Text {
                        id: versionLabel
                        anchors.centerIn: parent
                        text: tab.card ? tab.card.versionLabel : ""
                        color: theme.accent
                        font.pixelSize: 10
                        font.bold: true
                        font.family: theme.monoFamily
                    }
                }

                CardField {
                    Layout.fillWidth: true
                    label: qsTr("名字")
                    fieldKey: "name"
                    value: tab.field("name")
                    singleLine: true
                    onEdited: function (key, text) { tab.applyField(key, text) }
                }
            }

            Text {
                Layout.fillWidth: true
                visible: text.length > 0
                text: tab.metaText()
                color: theme.textDim
                font.pixelSize: 11
                elide: Text.ElideRight
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                AccentButton {
                    label: qsTr("导入 JSON…")
                    primary: false
                    onClicked: tab.importJsonRequested()
                }

                AccentButton {
                    label: qsTr("导出 JSON…")
                    primary: false
                    onClicked: tab.exportJsonRequested()
                }

                Item { Layout.fillWidth: true }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: theme.border
            }

            // ── 标签 ──────────────────────────────────────
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6

                Text {
                    text: qsTr("标签")
                    color: theme.textDim
                    font.pixelSize: 10
                    font.letterSpacing: 1
                }

                TagEditor {
                    Layout.fillWidth: true
                    tags: tab.card ? tab.card.tags : []
                    onChanged: function (tags) {
                        if (!tab.card)
                            return
                        tab.card.tags = tags
                        bridge.set_tags(tags)
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: theme.border
            }

            // ── 文本字段 ──────────────────────────────────
            Repeater {
                model: [
                    { key: "description", label: qsTr("描述") },
                    { key: "personality", label: qsTr("性格") },
                    { key: "scenario", label: qsTr("场景") },
                    { key: "firstMes", label: qsTr("开场白") },
                    { key: "mesExample", label: qsTr("示例对话") },
                    { key: "systemPrompt", label: qsTr("系统提示") },
                    { key: "postHistoryInstructions", label: qsTr("历史后指令") },
                    { key: "creatorNotes", label: qsTr("作者备注") }
                ]

                CardField {
                    Layout.fillWidth: true
                    label: modelData.label
                    fieldKey: modelData.key
                    value: tab.field(modelData.key)
                    onEdited: function (key, text) { tab.applyField(key, text) }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: theme.border
            }

            // ── 备用开场白 ────────────────────────────────
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 8

                Text {
                    text: qsTr("备用开场白")
                    color: theme.textDim
                    font.pixelSize: 10
                    font.letterSpacing: 1
                }

                GreetingEditor {
                    Layout.fillWidth: true
                    greetings: tab.card ? tab.card.alternateGreetings : []
                    onChanged: function (greetings) {
                        if (!tab.card)
                            return
                        tab.card.alternateGreetings = greetings
                        bridge.set_greetings(greetings)
                    }
                }
            }

            // ── 附加信息（只读） ──────────────────────────
            Text {
                Layout.fillWidth: true
                visible: text.length > 0
                text: tab.card ? tab.card.extraSummary : ""
                color: theme.textDim
                font.pixelSize: 10
                wrapMode: Text.WrapAtWordBoundaryOrAnywhere
            }

            Item { Layout.fillHeight: true }
        }
    }

    // ── 没有卡片 ────────────────────────────────────────
    ColumnLayout {
        anchors.centerIn: parent
        width: Math.min(parent.width - 80, 460)
        spacing: 8
        visible: !tab.card

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: "◇"
            color: theme.textDim
            font.pixelSize: 30
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: qsTr("这个 PNG 不含角色卡数据")
            color: theme.textMuted
            font.pixelSize: 14
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: qsTr("角色卡需要 chara（V1/V2）或 ccv3（V3）文本块。普通 PNG 仍可在另外两个页签查看元数据。")
            color: theme.textDim
            font.pixelSize: 11
            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
        }
    }
}
