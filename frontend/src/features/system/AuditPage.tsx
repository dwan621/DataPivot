import { DownloadOutlined, ReloadOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  DatePicker,
  Descriptions,
  Drawer,
  Input,
  Select,
  Space,
  Table,
  Tag,
  Typography,
  message,
} from "antd";
import type { Dayjs } from "dayjs";
import { useMemo, useState } from "react";

import { useApi } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { actorLabel, auditActionLabel, formatDateTime, truncateId } from "../../utils/labels";
import { useAuthStore } from "../auth/authStore";

interface AuditLog {
  id: string;
  actor_type: string;
  actor_id: string | null;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  ip: string | null;
  trace_id: string | null;
  created_at: string;
}

interface UserOption {
  id: string;
  username: string;
}

async function copyText(value: string, successMessage = "已复制") {
  try {
    await navigator.clipboard.writeText(value);
    message.success(successMessage);
  } catch {
    message.error("复制失败");
  }
}

export function AuditPage() {
  const token = useAuthStore((state) => state.accessToken);
  const [action, setAction] = useState("");
  const [actorId, setActorId] = useState("");
  const [resourceType, setResourceType] = useState("");
  const [range, setRange] = useState<[Dayjs, Dayjs] | null>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [selected, setSelected] = useState<AuditLog | null>(null);
  const [exporting, setExporting] = useState(false);

  const { data: users } = useApi<{ items: UserOption[]; total: number }>("/users?page_size=200");
  const userNames = useMemo(
    () => new Map((users?.items ?? []).map((user) => [user.id, user.username])),
    [users],
  );

  const params = useMemo(() => {
    const next = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
    });
    if (action) {
      next.set("action", action);
    }
    if (actorId) {
      next.set("actor_id", actorId);
    }
    if (resourceType) {
      next.set("resource_type", resourceType);
    }
    if (range?.[0]) {
      next.set("start", range[0].startOf("day").toISOString());
    }
    if (range?.[1]) {
      next.set("end", range[1].endOf("day").toISOString());
    }
    return next.toString();
  }, [page, pageSize, action, actorId, resourceType, range]);

  const { data, isLoading, isFetching, error, refetch } = useApi<{
    items: AuditLog[];
    total: number;
  }>(`/audit-logs?${params}`, [`audit-${params}`]);

  const resetPage = () => setPage(1);

  const resetFilters = () => {
    setAction("");
    setActorId("");
    setResourceType("");
    setRange(null);
    resetPage();
  };

  const exportCsv = async () => {
    if (!token) {
      return;
    }
    setExporting(true);
    try {
      const response = await fetch(`/api/v1/audit-logs/export.csv?${params}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) {
        throw new Error(`导出失败: ${response.status}`);
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "audit-logs.csv";
      link.click();
      URL.revokeObjectURL(url);
      message.success("审计日志已导出");
    } catch (error) {
      message.error(error instanceof Error ? error.message : "导出失败");
    } finally {
      setExporting(false);
    }
  };

  return (
    <>
      <PageHeader
        title="审计日志"
        description="查询用户与系统操作记录，按时间、动作和资源筛选，并导出 CSV。"
        meta={
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            共 {data?.total ?? 0} 条记录
          </Typography.Text>
        }
        extra={
          <Space>
            <Button icon={<ReloadOutlined />} loading={isFetching} onClick={() => refetch()}>
              刷新
            </Button>
            <Button
              icon={<DownloadOutlined />}
              loading={exporting}
              onClick={exportCsv}
              disabled={!data?.items.length}
            >
              导出 CSV
            </Button>
          </Space>
        }
      />

      <Card>
        <Space wrap style={{ marginBottom: 16 }}>
          <Input.Search
            allowClear
            placeholder="动作，如 user.create"
            style={{ width: 220 }}
            onSearch={(value) => {
              setAction(value);
              resetPage();
            }}
            onChange={(event) => {
              if (!event.target.value) {
                setAction("");
              }
            }}
          />
          <Input.Search
            allowClear
            placeholder="操作者 ID"
            style={{ width: 220 }}
            onSearch={(value) => {
              setActorId(value);
              resetPage();
            }}
            onChange={(event) => {
              if (!event.target.value) {
                setActorId("");
              }
            }}
          />
          <Select
            allowClear
            showSearch
            placeholder="资源类型"
            style={{ width: 180 }}
            value={resourceType || undefined}
            onChange={(value) => {
              setResourceType(value ?? "");
              resetPage();
            }}
            options={[
              { value: "user", label: "用户" },
              { value: "role", label: "角色" },
              { value: "policy", label: "数据权限" },
              { value: "datasource", label: "数据源" },
              { value: "metric", label: "指标" },
              { value: "api", label: "数据服务" },
              { value: "quality", label: "数据质量" },
              { value: "standard", label: "数据标准" },
            ]}
          />
          <DatePicker.RangePicker
            allowClear
            value={range}
            onChange={(value) => {
              setRange(value?.[0] && value[1] ? [value[0], value[1]] : null);
              resetPage();
            }}
          />
          <Button onClick={resetFilters}>重置</Button>
        </Space>

        <QueryError error={error} onRetry={() => refetch()} />
        <Table<AuditLog>
          rowKey="id"
          loading={isLoading}
          dataSource={data?.items ?? []}
          scroll={{ x: "max-content" }}
          onRow={(row) => ({
            onClick: () => setSelected(row),
            style: { cursor: "pointer" },
          })}
          locale={{
            emptyText: <EmptyHint description="没有匹配的审计记录，调整筛选条件试试。" />,
          }}
          pagination={{
            current: page,
            pageSize,
            total: data?.total ?? 0,
            showSizeChanger: true,
            showTotal: (total) => `共 ${total} 条记录`,
            onChange: (nextPage, nextSize) => {
              setPage(nextPage);
              setPageSize(nextSize);
            },
          }}
          columns={[
            {
              title: "时间",
              dataIndex: "created_at",
              render: (value: string) => formatDateTime(value),
            },
            {
              title: "操作者",
              key: "actor",
              render: (_, row) => {
                const name =
                  row.actor_id && userNames.has(row.actor_id)
                    ? userNames.get(row.actor_id)
                    : truncateId(row.actor_id, 8);
                return (
                  <Space direction="vertical" size={0}>
                    <span>{name ?? "-"}</span>
                    <Tag>{actorLabel(row.actor_type)}</Tag>
                  </Space>
                );
              },
            },
            {
              title: "动作",
              dataIndex: "action",
              render: (value: string) => auditActionLabel(value),
            },
            {
              title: "资源",
              key: "resource",
              render: (_, row) => `${row.resource_type ?? "-"} / ${row.resource_id ?? "-"}`,
            },
            {
              title: "IP",
              dataIndex: "ip",
              render: (value: string | null) => value ?? "-",
            },
            {
              title: "trace_id",
              dataIndex: "trace_id",
              render: (value: string | null) =>
                value ? <Typography.Text code>{truncateId(value, 12)}</Typography.Text> : "-",
            },
          ]}
        />
      </Card>

      <Drawer
        title="审计详情"
        open={Boolean(selected)}
        width={680}
        onClose={() => setSelected(null)}
        extra={
          selected ? (
            <Button
              size="small"
              onClick={() => copyText(JSON.stringify(selected, null, 2), "详情已复制")}
            >
              复制详情
            </Button>
          ) : null
        }
      >
        {selected ? (
          <Space direction="vertical" size="middle" style={{ width: "100%" }}>
            <Descriptions column={1} size="small" bordered>
              <Descriptions.Item label="ID">{selected.id}</Descriptions.Item>
              <Descriptions.Item label="时间">
                {formatDateTime(selected.created_at)}
              </Descriptions.Item>
              <Descriptions.Item label="动作">
                {auditActionLabel(selected.action)}
                <Typography.Text type="secondary"> ({selected.action})</Typography.Text>
              </Descriptions.Item>
              <Descriptions.Item label="操作者">
                {selected.actor_id
                  ? (userNames.get(selected.actor_id) ?? selected.actor_id)
                  : actorLabel(selected.actor_type)}
              </Descriptions.Item>
              <Descriptions.Item label="资源">
                {selected.resource_type} / {selected.resource_id}
              </Descriptions.Item>
              <Descriptions.Item label="IP">{selected.ip ?? "-"}</Descriptions.Item>
              <Descriptions.Item label="trace_id">
                {selected.trace_id ? (
                  <Typography.Text code copyable={{ text: selected.trace_id }}>
                    {selected.trace_id}
                  </Typography.Text>
                ) : (
                  "-"
                )}
              </Descriptions.Item>
            </Descriptions>
            <Card size="small" title="变更前">
              <pre style={{ whiteSpace: "pre-wrap", margin: 0 }}>
                {JSON.stringify(selected.before ?? {}, null, 2)}
              </pre>
            </Card>
            <Card size="small" title="变更后">
              <pre style={{ whiteSpace: "pre-wrap", margin: 0 }}>
                {JSON.stringify(selected.after ?? {}, null, 2)}
              </pre>
            </Card>
          </Space>
        ) : null}
      </Drawer>
    </>
  );
}
