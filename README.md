# 西门子嵌饮机 Home Assistant 集成

西门子嵌入式净饮机（IQ700 / WS7061BB1C）Home Assistant 云集成，通过晶御智能微信体系后端 API（solution.home-connect.cn）接入设备数据与控制能力。

## 功能特性

- **28 个实体**：传感器（TDS / 滤芯 / 运行状态 / 用水报告）+ 控制类实体（开关 / 选择 / 数字）
- **accessToken 自动续期**：配置 encryptedData（稳定长期账户凭证，无一次性校验），token 失效时自动换取新 token 并写回配置，无需重新登录
- **设备控制**：夜间模式、童锁、同步设定、屏幕亮度、屏幕休眠时间、夜间模式起止时间，控制指令按小程序同款组合格式下发
- **今日用水报告**：今日出水量 / 今日出水次数（来自 usagereport 月度明细，按日期索引取当天记录）
- **网络抖动容错**：业务错误码 950005（服务端网络超时）自动重试 3 次

## 接入实体

### 传感器（21 个）

| 实体 | 说明 |
| --- | --- |
| 嵌饮机状态 | 设备整体状态（在线 / 运行状态 / 电源） |
| TDS 值显示-原水 / TDS 值显示-净水 | 过滤前后水质 TDS |
| 滤芯 1/2 使用百分比 | RO 反渗透 / PCF 复合滤芯使用进度 |
| 滤芯 1/2 剩余寿命 | 剩余天数 |
| 运行状态 / 门状态 / 积水盒状态 / 童锁状态 / 清洁状态 | 设备状态组 |
| 冲洗提醒 | 自动冲洗提示 |
| 本地控制激活 | 是否正在机器上本地操作 |
| 机器使用时间 | 健康饮水天数 |
| 机器过滤水量（累计净水量） | 累计 L |
| 机器错误码 | 故障码 |
| 夜间模式开关 / 同步设定 | 状态镜像（传感器） |
| 今日出水量 / 今日出水次数 | 当日用水报告 |

### 控制类（7 个）

| 类型 | 实体 | 说明 |
| --- | --- | --- |
| switch | 夜间模式开关 | 开 / 关 |
| switch | 同步设定 | 开 / 关 |
| switch | 设置童锁开关 | 开 / 关（v1.1 新增） |
| select | 待机时长（屏幕休眠时间） | 30s / 60s / 180s / 300s |
| select | 夜间模式亮度设置（屏幕亮度） | 最低 ~ 最高 |
| number | 夜间模式开始 / 结束时间 | HHMM 数字（如 2100 = 21:00） |

## 安装

### 方式一 HA 内置 Marketplace 安装（推荐，HA 2026.11+）

前置条件：仓库已发布，地址 **https://github.com/lxg20082008/siemens-water**。

1. 「设置」→「Marketplace」（HA 2026.11 起内置商店，替代 HACS）
2. 右上角「Add from link」→ 输入 `lxg20082008/siemens-water`
3. 类型若未自动识别，手动选 `integration` → Add
4. 打开仓库页 → Install → 确认版本 → 重启 Home Assistant
5. 「设置」→「设备与服务」→「添加集成」→ 搜索 `西门子嵌饮机`（siemens_water）

注意：首次使用「Add from link」自定义仓库需先连接 GitHub 账号（Marketplace 右上角菜单 → 重新配置 → 设备码授权流程，只读权限，可随时在 GitHub 撤销）。

### 方式二 手动复制

1. 将 `custom_components/siemens_water` 整个目录复制到 HA 配置目录的 `custom_components/` 下
2. 重启 Home Assistant
3. 「设置」→「设备与服务」→「添加集成」→ 搜索 `西门子嵌饮机`（siemens_water）

## 配置

添加集成时填写两个字段：

- **accessToken**（必填）：晶御微信体系 JWT，从抓包获取
- **encryptedData**（可选，强烈建议填写）：账户稳定凭证（hex 字符串），用于 token 自动续期。实测无一次性/时间戳校验，旧值重放仍成功

### 抓包获取凭证

在 Windows 微信里打开晶御智能小程序（嵌饮机页面），用 mitmproxy 抓取 HTTPS 流量：

- `accessToken`：任意接口响应中的 JWT（`eyJ...` 三段点分格式），或 `getAccountToken` 响应体 `data.accessToken`
- `encryptedData`：`getAccountToken` **请求体**中的 `encryptedData` 字段（hex 字符串，长度 > 64）

也可使用仓库内 `tools/extract_token.py` 自动从 flows 文件中提取（优先取响应体 JWT，encryptedData 从请求体提取）。

## 更新记录

### v1.1（2026-12-19）
- 修复今日出水量/出水次数恒为未知：usagereport 的 usageArray 按日期索引（[0] 为本月 1 号），接口从不返回 `cur:true`，改为按当天日期取数
- 新增童锁控制开关（cldlock_set，小程序设置页项目）

### v1.0（2026-12-15）
- 初版：28 实体、token 自动续期、控制指令（DatConfig=SetCollect 组合格式）

## 注意事项

- **设备离线时全部实体变为不可用**：settings 接口需要西门子云端实时查询设备，设备断电 / 断网时服务端返回业务错误 950005（网络超时），集成重试 3 次后本轮更新失败
- **950005 偶发抖动**：实测约每 11 分钟出现一次网络超时，已内置自动重试，不影响最终数据
- **控制指令下发格式**：单独下发不生效，必须组合 `DatConfig=SetCollect` 数据操作字段（小程序同款），集成已内置
- **轮询间隔**：120 秒
- **令牌有效期**：accessToken 为 JWT，约 24 小时；配置 encryptedData 后自动续期
