# -*- coding: utf-8 -*-
"""生成 HealthPush 快捷指令（未签名 .shortcut 文件）"""
import plistlib
import uuid

ORC = "\uFFFC"


def U():
    return str(uuid.uuid4()).upper()


def out_ref(u, name="Text"):
    return {"Type": "ActionOutput", "OutputName": name, "OutputUUID": u}


def wftext(s, refs=None):
    refs = refs or []
    attachments = {}
    pos = 0
    i = 0
    for ch in s:
        if ch == ORC:
            attachments["{%d, 1}" % pos] = refs[i]
            i += 1
        pos += len(ch.encode("utf-16-le")) // 2
    return {"Value": {"string": s, "attachmentsByRange": attachments},
            "WFSerializationType": "WFTextTokenString"}


def plain(s):
    return {"Value": {"string": s, "attachmentsByRange": {}},
            "WFSerializationType": "WFTextTokenString"}


actions = []


def add(ident, params):
    actions.append({"WFWorkflowActionIdentifier": ident,
                    "WFWorkflowActionParameters": params})


# (key, Shortcuts 里“查找健康样本”的类型名, 往前取几天, 最多取几条)
metrics = [
    ("steps", "Steps", 1, 500),
    ("hr", "Heart Rate", 1, 1),
    ("rhr", "Resting Heart Rate", 7, 1),
    ("hrv", "Heart Rate Variability", 7, 1),
    ("spo2", "Blood Oxygen", 7, 1),
    ("weight", "Weight", 30, 1),
    ("active", "Active Calories", 1, 500),
    ("exercise", "Exercise Time", 1, 200),
]

for key, label, days, limit in metrics:
    add("is.workflow.actions.filter.health.quantity", {
        "UUID": U(),
        "WFContentItemFilter": {
            "Value": {
                "WFActionParameterFilterPrefix": 1,
                "WFContentPredicateBoundedDate": False,
                "WFActionParameterFilterTemplates": [
                    {"Bounded": True, "Operator": 4, "Property": "Type",
                     "Removable": False,
                     "Values": {"Enumeration": {"Value": label,
                                                "WFSerializationType": "WFStringSubstitutableState"}}},
                    {"Bounded": True, "Operator": 1001, "Property": "Start Date",
                     "Removable": False,
                     "Values": {"Number": str(days), "Unit": 16}},
                ],
            },
            "WFSerializationType": "WFContentPredicateTableTemplate",
        },
        "WFContentItemSortProperty": "Start Date",
        "WFContentItemSortOrder": "Latest First",
        "WFContentItemLimitEnabled": True,
        "WFContentItemLimitNumber": float(limit),
    })

    add("is.workflow.actions.properties.health.quantity", {
        "UUID": U(),
        "WFContentItemPropertyName": "Value",
    })

    comb_uuid = U()
    add("is.workflow.actions.text.combine", {
        "UUID": comb_uuid,
        "WFTextSeparator": "Custom",
        "WFTextCustomSeparator": ",",
    })

    txt_uuid = U()
    add("is.workflow.actions.gettext", {
        "UUID": txt_uuid,
        "WFTextActionText": wftext(key + "=" + ORC, [out_ref(comb_uuid, "Text")]),
    })

# 把上面 8 段文本按行拼起来
tail_uuid = U()
add("is.workflow.actions.text.combine", {
    "UUID": tail_uuid,
    "WFTextSeparator": "New Lines",
})

# POST 到 ntfy
add("is.workflow.actions.downloadurl", {
    "UUID": U(),
    "WFURL": plain("https://ntfy.sh/dafeiyu-health-43599437"),
    "WFHTTPMethod": "POST",
    "WFHTTPBodyType": "File",
    "WFRequestVariable": {
        "Value": out_ref(tail_uuid, "Text"),
        "WFSerializationType": "WFTextTokenAttachment",
    },
})

doc = {
    "WFWorkflowName": "健康推送",
    "WFWorkflowActions": actions,
    "WFWorkflowImportQuestions": [],
    "WFWorkflowIcon": {"WFWorkflowIconGlyphNumber": 59511,
                       "WFWorkflowIconStartColor": 4282601983},
    "WFWorkflowClientVersion": "2607.0.2",
    "WFWorkflowMinimumClientVersion": 900,
    "WFWorkflowMinimumClientVersionString": "900",
    "WFWorkflowHasShortcutInputVariables": False,
    "WFWorkflowInputContentItemClasses": [],
    "WFWorkflowOutputContentItemClasses": [],
    "WFWorkflowTypes": [],
}

out = r"D:\小鱼的办公室\02_脚本\HealthPush\健康推送.unsigned.shortcut"
with open(out, "wb") as f:
    plistlib.dump(doc, f, fmt=plistlib.FMT_BINARY)

print("wrote", out, len(actions), "actions")
