"""常量定义：西门子嵌饮机（BIWD）云 API 集成"""

DOMAIN = "siemens_water"

# 晶御智能（微信体系）后端
API_BASE = "https://solution.home-connect.cn"

# 嵌饮机设备类型标识
BIWD_TYPE = "BIWD"

# 账户凭证 encryptedData（稳定长期有效，用于 token 自动续期）
ENCRYPTED_DATA = "encrypted_data"

# 轮询间隔（秒）
SCAN_INTERVAL = 120

# 设置项 key → 传感器映射（param 字段）
# 精选核心实体：TDS、滤芯、运行状态等
SETTINGS_PARAMS = [
    "tds_rw",      # TDS 原水
    "tds_wp",      # TDS 净水
    "filt1_usage", # 滤芯1使用百分比
    "filt2_usage", # 滤芯2使用百分比
    "filt1_rest",  # 滤芯1剩余寿命(天)
    "filt2_rest",  # 滤芯2剩余寿命(天)
    "run_sta",     # 运行状态
    "dr_sta",      # 门状态
    "wt_tk_sta",   # 积水盒状态
    "cld_lock",    # 童锁状态
    "clean_sta",   # 清洁状态
    "wash_request",# 冲洗提醒
    "oly_oper",    # 本地控制激活
    "use_tm",      # 机器使用时间
    "filter_vol",  # 机器过滤水量
    "err_code1",   # 机器错误码
    "nm_sta",      # 夜间模式开关
    "synch_set",   # 同步设定(RW)
]

# 控制类实体参数（blSimpleSettings 端点实测可写）
SELECT_PARAMS = [
    "standby_tm",  # 待机时长（30s/60s/180s/300s）
    "nm_bright",   # 夜间模式亮度（最低~最高）
]
SWITCH_PARAMS = [
    "nm_sta",      # 夜间模式开关
    "synch_set",   # 同步设定
    "cldlock_set", # 设置童锁开关（小程序设置页项目）
]
NUMBER_PARAMS = [
    "nm_start",  # 夜间模式开始时间（HHMM 格式数字，如 2100=21:00）
    "nm_end",    # 夜间模式结束时间
]
