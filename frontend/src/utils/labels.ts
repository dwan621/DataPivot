import dayjs from "dayjs";

export interface TagVisual {
  label: string;
  color: string;
}

const STATUS_LABELS: Record<string, string> = {
  active: "启用",
  inactive: "停用",
  enabled: "已启用",
  disabled: "已停用",
  succeeded: "成功",
  success: "成功",
  failed: "失败",
  failure: "失败",
  running: "运行中",
  queued: "排队中",
  pending: "等待中",
  created: "已建表",
  published: "已发布",
  imported: "已导入",
  synced: "已同步",
  draft: "草稿",
  certified: "已认证",
  deprecated: "已废弃",
  revoked: "已撤销",
  error: "错误",
  cancelled: "已取消",
  paused: "已暂停",
  ok: "正常",
  warning: "警告",
  down: "异常",
  unknown: "未知",
};

const STATUS_COLORS: Record<string, string> = {
  active: "green",
  enabled: "green",
  succeeded: "green",
  success: "green",
  created: "green",
  published: "green",
  imported: "green",
  synced: "green",
  certified: "green",
  ok: "green",
  failed: "red",
  failure: "red",
  error: "red",
  down: "red",
  deprecated: "red",
  revoked: "red",
  running: "blue",
  queued: "blue",
  pending: "blue",
  warning: "orange",
  paused: "default",
  cancelled: "default",
  inactive: "default",
  disabled: "default",
  draft: "default",
  unknown: "default",
};

const TYPE_LABELS: Record<string, string> = {
  mysql: "MySQL",
  file: "文件",
  full: "全量",
  incremental: "增量",
  atomic: "原子指标",
  derived: "派生指标",
  composite: "复合指标",
  metric: "指标",
  sql: "SQL",
  string: "字符串",
  date: "日期",
  number: "数值",
  etl: "ETL",
  local: "本地",
  ds: "DolphinScheduler",
  minio: "MinIO",
  s3: "S3",
  user: "用户",
  role: "角色",
  action: "操作",
  menu: "菜单",
  api: "接口",
  allow: "允许",
  deny: "拒绝",
  system: "系统",
  full_mask: "全掩码",
  partial: "部分保留",
  hash: "哈希",
  admin: "管理员",
  ops: "数据运维",
  engineer: "数据工程师",
  analyst: "数据分析师",
  viewer: "业务用户",
};

const ROLE_LABELS: Record<string, string> = {
  admin: "管理员",
  ops: "数据运维",
  engineer: "数据工程师",
  analyst: "数据分析师",
  viewer: "业务用户",
};

const ROLE_COLORS: Record<string, string> = {
  admin: "gold",
  ops: "purple",
  engineer: "blue",
  analyst: "green",
  viewer: "default",
};

const CERTIFICATION_LABELS: Record<string, string> = {
  certified: "已认证",
  draft: "草稿",
  deprecated: "已废弃",
};

const CERTIFICATION_COLORS: Record<string, string> = {
  certified: "green",
  draft: "blue",
  deprecated: "red",
};

const MASK_LABELS: Record<string, string> = {
  full: "全掩码",
  partial: "部分保留",
  hash: "哈希",
};

const ACTOR_LABELS: Record<string, string> = {
  user: "用户",
  system: "系统",
};

const RESOURCE_LABELS: Record<string, string> = {
  auth: "认证",
  user: "用户",
  role: "角色",
  permission: "权限",
  policy: "数据权限",
  datasource: "数据源",
  ingestion: "数据采集",
  warehouse: "数仓",
  catalog: "元数据",
  metric: "指标",
  dimension: "维度",
  api: "数据服务",
  quality: "数据质量",
  standard: "数据标准",
  scheduler: "调度",
  system: "系统",
};

const ACTION_LABELS: Record<string, string> = {
  create: "创建",
  update: "更新",
  delete: "删除",
  run: "运行",
  publish: "发布",
  trigger: "触发",
  login: "登录",
  logout: "退出",
  export: "导出",
  reset_password: "重置密码",
  test: "测试",
  sync: "同步",
  import: "导入",
  certify: "认证",
  toggle: "切换状态",
  start: "启动",
  stop: "停止",
  query: "查询",
  invoke: "调用",
};

export function statusVisual(status: string | null | undefined): TagVisual {
  if (!status) {
    return { label: "-", color: "default" };
  }
  return {
    label: STATUS_LABELS[status] ?? status,
    color: STATUS_COLORS[status] ?? "default",
  };
}

export function typeLabel(value: string | null | undefined): string {
  if (!value) {
    return "-";
  }
  return TYPE_LABELS[value] ?? value;
}

export function roleLabel(value: string): string {
  return ROLE_LABELS[value] ?? value;
}

export function roleColor(value: string): string {
  return ROLE_COLORS[value] ?? "default";
}

export function certificationVisual(value: string): TagVisual {
  return {
    label: CERTIFICATION_LABELS[value] ?? value,
    color: CERTIFICATION_COLORS[value] ?? "default",
  };
}

export function maskLabel(value: string | null | undefined): string {
  if (!value) {
    return "-";
  }
  return MASK_LABELS[value] ?? value;
}

export function actorLabel(value: string | null | undefined): string {
  if (!value) {
    return "-";
  }
  return ACTOR_LABELS[value] ?? value;
}

export function auditActionLabel(action: string | null | undefined): string {
  if (!action) {
    return "-";
  }
  const [resource, verb] = action.split(".");
  if (!verb) {
    return action;
  }
  const resourceLabel = RESOURCE_LABELS[resource];
  const verbLabel = ACTION_LABELS[verb];
  if (resourceLabel && verbLabel) {
    return `${verbLabel}${resourceLabel}`;
  }
  return action;
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) {
    return "-";
  }
  const parsed = dayjs(value);
  return parsed.isValid() ? parsed.format("YYYY-MM-DD HH:mm") : value;
}

export function formatDate(value: string | null | undefined): string {
  if (!value) {
    return "-";
  }
  const parsed = dayjs(value);
  return parsed.isValid() ? parsed.format("YYYY-MM-DD") : value;
}

export function formatNumber(value: number | string | null | undefined, digits = 0): string {
  if (value === null || value === undefined || value === "") {
    return "-";
  }
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return String(value);
  }
  return numeric.toLocaleString("zh-CN", {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  });
}

/** 输入值已经是百分数，例如 94.73 -> 94.7%。 */
export function formatPercent(value: number | string | null | undefined, digits = 1): string {
  if (value === null || value === undefined || value === "") {
    return "-";
  }
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return String(value);
  }
  return `${numeric.toFixed(digits)}%`;
}

/** 输入值是 0–1 的比率，例如 -0.040188 -> -4.0%。 */
export function formatRatioPercent(value: number | string | null | undefined, digits = 1): string {
  if (value === null || value === undefined || value === "") {
    return "-";
  }
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return String(value);
  }
  return `${(numeric * 100).toFixed(digits)}%`;
}

export function formatDuration(
  startedAt: string | null | undefined,
  finishedAt: string | null | undefined,
): string {
  if (!startedAt || !finishedAt) {
    return "-";
  }
  const start = dayjs(startedAt);
  const end = dayjs(finishedAt);
  if (!start.isValid() || !end.isValid()) {
    return "-";
  }
  const seconds = Math.max(0, end.diff(start, "second"));
  if (seconds < 60) {
    return `${seconds} 秒`;
  }
  const minutes = Math.floor(seconds / 60);
  const remain = seconds % 60;
  if (minutes < 60) {
    return `${minutes} 分 ${remain} 秒`;
  }
  return `${Math.floor(minutes / 60)} 小时 ${minutes % 60} 分`;
}

export function truncateId(value: string | null | undefined, length = 8): string {
  if (!value) {
    return "-";
  }
  return value.length > length ? value.slice(0, length) : value;
}
