import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

Item {
    id: tab

    property var card: null

    Theme { id: theme }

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

    Flickable {
        id: flick

        anchors.fill: parent
        visible: !!tab.card
        contentWidth: width
        contentHeight: column.implicitHeight + 28
        clip: true
        boundsBehavior: Flickable.StopAtBounds

        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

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

                Text {
                    Layout.fillWidth: true
                    text: tab.card ? tab.card.name : ""
                    color: theme.text
                    font.pixelSize: 20
                    font.bold: true
                    elide: Text.ElideRight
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

            Flow {
                Layout.fillWidth: true
                Layout.preferredHeight: implicitHeight
                spacing: 6
                visible: !!tab.card && tab.card.tags.length > 0

                Repeater {
                    model: tab.card ? tab.card.tags : []

                    Rectangle {
                        width: tagLabel.implicitWidth + 16
                        height: 21
                        radius: 10
                        color: theme.bgHover
                        border.width: 1
                        border.color: theme.borderStrong

                        Text {
                            id: tagLabel
                            anchors.centerIn: parent
                            text: modelData
                            color: theme.textMuted
                            font.pixelSize: 10
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: theme.border
            }

            // ── 文本字段 ──────────────────────────────────
            CardField { Layout.fillWidth: true; label: qsTr("描述"); value: tab.card ? tab.card.description : "" }
            CardField { Layout.fillWidth: true; label: qsTr("性格"); value: tab.card ? tab.card.personality : "" }
            CardField { Layout.fillWidth: true; label: qsTr("场景"); value: tab.card ? tab.card.scenario : "" }
            CardField { Layout.fillWidth: true; label: qsTr("开场白"); value: tab.card ? tab.card.firstMes : "" }
            CardField { Layout.fillWidth: true; label: qsTr("示例对话"); value: tab.card ? tab.card.mesExample : "" }
            CardField { Layout.fillWidth: true; label: qsTr("系统提示"); value: tab.card ? tab.card.systemPrompt : "" }
            CardField { Layout.fillWidth: true; label: qsTr("历史后指令"); value: tab.card ? tab.card.postHistoryInstructions : "" }
            CardField { Layout.fillWidth: true; label: qsTr("作者备注"); value: tab.card ? tab.card.creatorNotes : "" }

            // ── 备用开场白 ────────────────────────────────
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6
                visible: !!tab.card && tab.card.alternateGreetings.length > 0

                Text {
                    text: qsTr("备用开场白 · ") + (tab.card ? tab.card.alternateGreetings.length : 0)
                    color: theme.textDim
                    font.pixelSize: 10
                    font.letterSpacing: 1
                }

                Repeater {
                    model: tab.card ? tab.card.alternateGreetings : []

                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: greeting.implicitHeight + 18
                        radius: 7
                        color: theme.bgSunken
                        border.width: 1
                        border.color: theme.border

                        Text {
                            id: greeting
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10
                            text: (index + 1) + "  " + modelData
                            color: theme.textMuted
                            font.pixelSize: 11
                            lineHeight: 1.35
                            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                            textFormat: Text.PlainText
                        }
                    }
                }
            }

            // ── 附加信息 ──────────────────────────────────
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
        visible: tab.card === null || tab.card === undefined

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
