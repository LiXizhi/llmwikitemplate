# JSON 配置契约（version 1）

配置为技能同级 `config.json`，使用 UTF-8 标准 JSON，不含注释。配置中的相对路径
均相对该文件所在目录解析，与执行命令时的工作目录无关。
平台/profile/容器均在使用时核实；此文件约定配置，不代表已登录或已验证远端权限。

## 顶层字段

| 字段 | 含义 |
| --- | --- |
| `version` | 当前仅支持整数 `1`；其他版本停止加载并报告 |
| `timezone` | IANA 时区；日期计算及输出统一采用它，不用机器默认时区 |
| `defaultTaskSource` | 新建任务默认来源 ID；可为 `task` 或 `project-board`，未选择为 `null` |
| `defaultCalendarSource` | 排期默认来源 ID，必须是 `calendar`；未选择为 `null` |
| `hooks.online` / `hooks.offline` | 上下班调用开关；不代表定时运行或自动修改任务 |
| `sources` | 来源数组，可为空；查询只访问启用且可读来源 |

默认目标非空时须指向存在、启用、可读写且类型匹配的来源。缺失/失效的默认目标
只阻止依赖该默认的新建或排期；明确指定的有效目标与其他来源查询仍可使用。
默认目标为 `null` 时，先依据用户指定选择；未指定就询问，不自动选择列表第一项。

## 来源字段

| 字段 | 含义 |
| --- | --- |
| `id` | 配置内唯一的稳定别名，推荐小写 kebab-case；不是平台对象 ID |
| `platform` | `dingtalk` 或 `feishu` |
| `type` | `task`、`calendar` 或 `project-board` |
| `organization` | 用户配置的组织全称，用于定位并核验；未绑定来源可为空但必须禁用 |
| `account.mode` | 当前仅支持 `self`，即配置组织内经 CLI 核实的本人用户身份 |
| `account.profile` | 已核实的 CLI 账号/profile 定位值；`null` 表示在配置组织内解析，不接受默认组织替代 |
| `target` | 下表规定的目标定位方式 |
| `enabled` | 是否纳入查询和操作；禁用来源不访问远端 |
| `read` / `write` | 能力开关；写入要求同时可读，以支持修改前读取和结果核验 |

所有开关使用 JSON 布尔值。未知平台、类型、目标组合或重复别名不得猜测执行。
重复别名导致寻址不唯一时停止配置加载；独立来源缺项时隔离该来源并继续其他查询。
初始个人配置中的 `profile: null` 不表示组织已经过远端验证；第一次使用仍要核实。
`profile` 是定位提示，按平台 CLI 的当前账号选择机制使用，不把钉钉参数套到飞书。

## 目标定位

| 适用类型 | `target` 结构 | 使用方式 |
| --- | --- | --- |
| `task` | `{ "kind": "self" }` | 当前已核实用户的个人任务入口；不把“我创建的”当成“我执行的” |
| `task` | `{ "kind": "container", "id": "…", "url": "…" }` | 已核实的任务清单，平台不支持容器时报告；`url` 可省略 |
| `calendar` | `{ "kind": "primary-calendar" }` | 解析本人主日历，无法唯一确定时询问 |
| `calendar` | `{ "kind": "container", "id": "…", "url": "…" }` | 已核实的具体日历，`url` 可省略 |
| `project-board` | `{ "kind": "project-registry", "path": "../project-management/registry.json", "group": "…" }` | 在 registry 的对应平台数组中按 `group` 精确匹配唯一条目，使用该条目的 `issues` |

项目引用不复制 registry 的团队、机器人、群发送或报告空间配置。
取 `issues.url`、`issues.baseId`、`issues.tables.issues` 中已配置的定位信息，按平台
核实容器与组织；缺少必要定位时报告未配置，字段 schema 从平台现读，不存入此 JSON。
不使用 `docs`、`reportWorkspace` 或 `tables.log` 冒充任务看板。
飞书同样引用对应平台条目的 `issues`；平台容器 ID 的实际解释依官方技能核实。

## 配置与模板迁移

1. 新个人大脑用 [config.example.json](../config.example.json) 作为配置起点，
   不复制其他人的实际 `config.json`。示例全部禁用、默认目标为空、联动关闭。
2. 按用户选择填写组织，核实 CLI 本人身份及目标。只启用核实后的来源；
   用户已明确选择的默认组织可以先记录，首次实际操作再完成身份核实。
3. 选择默认任务/日历来源及上下班开关。日历、看板不是启用待办的前置条件。
4. 保留平台路由和所用的关联技能；没有 project-management 时不启用看板，
   没有 online-offline 时仍可独立使用任务技能。

扩展其他 CLI 应先增加经过核实的路由与配置约定，不在 JSON 中放任意 shell 命令。
配置保存可分享的定位信息，不保存密码、token、用户 ID 缓存或任务正文。
运行记录留在所在仓库的 `tmp/personal-task-management/`，跨机器重新核验身份。
