import { CopyOutlined, ReloadOutlined } from "@ant-design/icons";
import { Button, Card, Input, Select, Space, Table, Tag, Typography, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import { useMemo, useState } from "react";

import { apiPost, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { PermissionGate } from "../../components/PermissionGate";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { StatusTag, TypeTag } from "../../components/StatusTag";
import { formatDateTime, formatDuration, truncateId } from "../../utils/labels";
import { useAuthStore } from "../auth/authStore";

interface SchedulerWorkflow {
  id: string;
  name: string;
  type: string;
  adapter: string;
  external_id: string | null;
  status: string;
}

interface SchedulerRun {
  id: string;
  workflow_id: string;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  error: string | null;
}

const ACTIVE_RUN_STATUSES = ["running", "queued", "pending"];

export function SchedulingPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();

  const {
    data: workflows,
    isLoading: workflowsLoading,
    isFetching: workflowsFetching,
    error: workflowsError,
    refetch: refetchWorkflows,
  } = useApi<SchedulerWorkflow[]>("/scheduler/workflows");

  const [workflowSearch, setWorkflowSearch] = useState("");
  const [workflowType, setWorkflowType] = useState("");
  const [workflowStatus, setWorkflowStatus] = useState("");
  const [filterWorkflow, setFilterWorkflow] = useState<string | null>(null);
  const [runStatus, setRunStatus] = useState("");

  const runsPath = filterWorkflow
    ? `/scheduler/runs?page_size=50&workflow_id=${filterWorkflow}`
    : "/scheduler/runs?page_size=50";
  const {
    data: runs,
    isFetching: runsFetching,
    error: runsError,
    refetch: refetchRuns,
  } = useApi<{ items: SchedulerRun[]; total: number }>(runsPath, [runsPath], {
    refetchInterval: (query) => {
      const data = query.state.data as { items: SchedulerRun[] } | undefined;
      return data?.items.some((run) => ACTIVE_RUN_STATUSES.includes(run.status)) ? 5000 : false;
    },
  });

  const workflowNames = useMemo(
    () => new Map((workflows ?? []).map((workflow) => [workflow.id, workflow.name])),
    [workflows],
  );

  const filteredWorkflows = useMemo(() => {
    const keyword = workflowSearch.trim().toLowerCase();
    return (workflows ?? []).filter((workflow) => {
      if (workflowType && workflow.type !== workflowType) {
        return false;
      }
      if (workflowStatus && workflow.status !== workflowStatus) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      return [workflow.name, workflow.external_id ?? ""].join(" ").toLowerCase().includes(keyword);
    });
  }, [workflows, workflowSearch, workflowType, workflowStatus]);

  const filteredRuns = useMemo(
    () => (runs?.items ?? []).filter((run) => !runStatus || run.status === runStatus),
    [runs, runStatus],
  );

  const [triggering, setTriggering] = useState<string | null>(null);

  const trigger = async (workflow: SchedulerWorkflow) => {
    setTriggering(workflow.id);
    try {
      await apiPost<{ status: string }>(`/scheduler/workflows/${workflow.id}/trigger`, {}, token);
      message.success(`「${workflow.name}」已触发，运行状态将自动刷新`);
      await Promise.all([refetchWorkflows(), refetchRuns()]);
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "触发失败");
    } finally {
      setTriggering(null);
    }
  };

  const copyExternalId = async (value: string) => {
    try {
      await navigator.clipboard.writeText(value);
      message.success("外部 ID 已复制");
    } catch {
      message.error("复制失败");
    }
  };

  const workflowColumns: ColumnsType<SchedulerWorkflow> = [
    { title: "工作流", dataIndex: "name" },
    {
      title: "类型",
      dataIndex: "type",
      render: (value: string) => <TypeTag value={value} />,
    },
    {
      title: "适配器",
      dataIndex: "adapter",
      render: (value: string) => <TypeTag value={value} />,
    },
    {
      title: "外部 ID",
      dataIndex: "external_id",
      render: (value: string | null) =>
        value ? (
          <Space size={4}>
            <Typography.Text code>{truncateId(value, 12)}</Typography.Text>
            <Button
              size="small"
              type="text"
              icon={<CopyOutlined />}
              onClick={() => copyExternalId(value)}
            />
          </Space>
        ) : (
          "-"
        ),
    },
    {
      title: "状态",
      dataIndex: "status",
      render: (value: string) => <StatusTag status={value} />,
    },
    {
      title: "操作",
      key: "actions",
      render: (_, row) => (
        <Space wrap>
          <PermissionGate permission="dev:write">
            <Button
              size="small"
              type="primary"
              loading={triggering === row.id}
              onClick={() => trigger(row)}
            >
              触发
            </Button>
          </PermissionGate>
          <Button size="small" onClick={() => setFilterWorkflow(row.id)}>
            查看运行
          </Button>
        </Space>
      ),
    },
  ];

  const runColumns: ColumnsType<SchedulerRun> = [
    {
      title: "工作流",
      dataIndex: "workflow_id",
      render: (value: string) => workflowNames.get(value) ?? value.slice(0, 8),
    },
    {
      title: "状态",
      dataIndex: "status",
      render: (value: string) => <StatusTag status={value} />,
    },
    {
      title: "耗时",
      key: "duration",
      render: (_, row) => formatDuration(row.started_at, row.finished_at),
    },
    {
      title: "开始",
      dataIndex: "started_at",
      render: (value: string | null) => formatDateTime(value),
    },
    {
      title: "结束",
      dataIndex: "finished_at",
      render: (value: string | null) => formatDateTime(value),
    },
    {
      title: "错误",
      dataIndex: "error",
      ellipsis: true,
      render: (value: string | null) =>
        value ? <Typography.Text type="danger">{value}</Typography.Text> : "-",
    },
  ];

  return (
    <>
      <PageHeader
        title="调度中心"
        description="查看 ETL 工作流状态，手动触发运行并追踪执行结果。"
        extra={
          <Button
            icon={<ReloadOutlined />}
            loading={workflowsFetching || runsFetching}
            onClick={() => {
              void refetchWorkflows();
              void refetchRuns();
            }}
          >
            刷新
          </Button>
        }
      />

      <Card
        title="工作流"
        extra={
          <Space wrap>
            <Input.Search
              allowClear
              placeholder="搜索工作流 / 外部 ID"
              style={{ width: 220 }}
              onSearch={setWorkflowSearch}
              onChange={(event) => {
                if (!event.target.value) {
                  setWorkflowSearch("");
                }
              }}
            />
            <Select
              allowClear
              placeholder="类型"
              style={{ width: 120 }}
              value={workflowType || undefined}
              onChange={(value) => setWorkflowType(value ?? "")}
              options={[
                { value: "etl", label: "ETL" },
                { value: "quality", label: "质量" },
                { value: "ingestion", label: "采集" },
              ]}
            />
            <Select
              allowClear
              placeholder="状态"
              style={{ width: 120 }}
              value={workflowStatus || undefined}
              onChange={(value) => setWorkflowStatus(value ?? "")}
              options={[
                { value: "active", label: "启用" },
                { value: "inactive", label: "停用" },
              ]}
            />
          </Space>
        }
      >
        <QueryError error={workflowsError} onRetry={() => refetchWorkflows()} />
        <Table<SchedulerWorkflow>
          rowKey="id"
          loading={workflowsLoading}
          dataSource={filteredWorkflows}
          columns={workflowColumns}
          scroll={{ x: "max-content" }}
          locale={{
            emptyText: (
              <EmptyHint description="暂无调度工作流，先在数仓开发中发布一个 ETL 任务。" />
            ),
          }}
          pagination={{
            pageSize: 10,
            showSizeChanger: true,
            showTotal: (total) => `共 ${total} 个工作流`,
          }}
        />
      </Card>

      <Card
        title={
          filterWorkflow
            ? `运行记录 · ${workflowNames.get(filterWorkflow) ?? filterWorkflow}`
            : "运行记录"
        }
        style={{ marginTop: 16 }}
        extra={
          <Space wrap>
            <Button size="small" disabled={!filterWorkflow} onClick={() => setFilterWorkflow(null)}>
              查看全部运行
            </Button>
            <Select
              allowClear
              showSearch
              optionFilterProp="label"
              placeholder="筛选工作流"
              style={{ width: 220 }}
              value={filterWorkflow ?? undefined}
              onChange={(value) => setFilterWorkflow(value ?? null)}
              options={(workflows ?? []).map((workflow) => ({
                value: workflow.id,
                label: workflow.name,
              }))}
            />
            <Select
              allowClear
              placeholder="状态"
              style={{ width: 130 }}
              value={runStatus || undefined}
              onChange={(value) => setRunStatus(value ?? "")}
              options={[
                { value: "running", label: "运行中" },
                { value: "succeeded", label: "成功" },
                { value: "failed", label: "失败" },
              ]}
            />
            <Button icon={<ReloadOutlined />} loading={runsFetching} onClick={() => refetchRuns()}>
              刷新
            </Button>
            {ACTIVE_RUN_STATUSES.some((status) =>
              (runs?.items ?? []).some((run) => run.status === status),
            ) ? (
              <Tag color="processing">运行中任务每 5 秒自动刷新</Tag>
            ) : null}
          </Space>
        }
      >
        <QueryError error={runsError} onRetry={() => refetchRuns()} />
        <Table<SchedulerRun>
          rowKey="id"
          dataSource={filteredRuns}
          columns={runColumns}
          scroll={{ x: "max-content" }}
          locale={{
            emptyText: <EmptyHint description="暂无运行记录，触发一次工作流后这里会出现记录。" />,
          }}
          pagination={{
            pageSize: 10,
            showSizeChanger: true,
            showTotal: (total) => `共 ${total} 条运行记录`,
          }}
        />
      </Card>
    </>
  );
}
