import { ReloadOutlined, UploadOutlined } from "@ant-design/icons";
import {
  Alert,
  AutoComplete,
  Button,
  Card,
  Descriptions,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Typography,
  Upload,
  message,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import { useEffect, useMemo, useState } from "react";

import { apiFetch } from "../../api/client";
import { apiPost, apiUpload, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { PermissionGate } from "../../components/PermissionGate";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { StatusTag, TypeTag } from "../../components/StatusTag";
import { formatDateTime, formatDuration, formatNumber } from "../../utils/labels";
import { useAuthStore } from "../auth/authStore";

interface DataSource {
  id: string;
  name: string;
  type: string;
  host: string;
  port: number;
  database: string;
  username: string;
  status: string;
}

interface IngestionTask {
  id: string;
  name: string;
  source_table: string;
  target_table: string;
  mode: string;
  watermark_column: string | null;
  status: string;
}

interface IngestionRun {
  id: string;
  task_id: string;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  rows_read: number;
  rows_written: number;
  error: string | null;
}

interface FileColumn {
  name: string;
  dtype: string;
  nullable: boolean;
  sample: string | null;
}

interface FileAsset {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  encoding: string | null;
  schema_info: {
    encoding?: string;
    row_count?: number;
    columns?: FileColumn[];
  };
  status: string;
  uploaded_by: string | null;
}

interface MappingRow {
  key: string;
  target: string;
  source: string;
}

const CRON_PRESETS = [
  { value: "0 2 * * *", label: "每天 02:00" },
  { value: "0 3 * * *", label: "每天 03:00" },
  { value: "0 * * * *", label: "每小时整点" },
  { value: "0 3 * * 1", label: "每周一 03:00" },
];

const ACTIVE_RUN_STATUSES = ["running", "queued", "pending"];

function formatBytes(value: number): string {
  if (!Number.isFinite(value)) {
    return "-";
  }
  if (value < 1024) {
    return `${value} B`;
  }
  if (value < 1024 * 1024) {
    return `${(value / 1024).toFixed(1)} KB`;
  }
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
}

function suggestTargetTable(filename: string): string {
  const base = filename
    .replace(/\.[^.]+$/, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
  return `ods_${base || "import"}`;
}

export function IntegrationPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();

  const {
    data: sources,
    isLoading: sourcesLoading,
    isFetching: sourcesFetching,
    error: sourcesError,
    refetch: refetchSources,
  } = useApi<DataSource[]>("/datasources");
  const {
    data: tasks,
    isLoading: tasksLoading,
    isFetching: tasksFetching,
    error: tasksError,
    refetch: refetchTasks,
  } = useApi<{ items: IngestionTask[]; total: number }>("/ingestion/tasks");
  const {
    data: runs,
    isFetching: runsFetching,
    error: runsError,
    refetch: refetchRuns,
  } = useApi<{ items: IngestionRun[]; total: number }>("/ingestion/runs", ["/ingestion/runs"], {
    refetchInterval: (query) => {
      const data = query.state.data as { items: IngestionRun[] } | undefined;
      return data?.items.some((run) => ACTIVE_RUN_STATUSES.includes(run.status)) ? 5000 : false;
    },
  });

  const [sourceSearch, setSourceSearch] = useState("");
  const [sourceType, setSourceType] = useState<string>("");
  const [taskSearch, setTaskSearch] = useState("");
  const [taskStatus, setTaskStatus] = useState<string>("");
  const [taskMode, setTaskMode] = useState<string>("");
  const [runTaskId, setRunTaskId] = useState<string>("");
  const [runStatus, setRunStatus] = useState<string>("");
  const [runSearch, setRunSearch] = useState("");

  const [sourceOpen, setSourceOpen] = useState(false);
  const [sourceForm] = Form.useForm();
  const [sourceSaving, setSourceSaving] = useState(false);
  const [taskOpen, setTaskOpen] = useState(false);
  const [taskForm] = Form.useForm();
  const [taskSaving, setTaskSaving] = useState(false);
  const [taskModeValue, setTaskModeValue] = useState("full");
  const [actionKey, setActionKey] = useState<string | null>(null);

  const [asset, setAsset] = useState<FileAsset | null>(null);
  const [uploading, setUploading] = useState(false);
  const [previewRows, setPreviewRows] = useState<Record<string, unknown>[]>([]);
  const [importOpen, setImportOpen] = useState(false);
  const [importForm] = Form.useForm();
  const [importSaving, setImportSaving] = useState(false);
  const [mappingRows, setMappingRows] = useState<MappingRow[]>([]);

  const taskNames = useMemo(
    () => new Map((tasks?.items ?? []).map((task) => [task.id, task.name])),
    [tasks],
  );
  const latestRunByTask = useMemo(() => {
    const map = new Map<string, IngestionRun>();
    for (const run of runs?.items ?? []) {
      if (!map.has(run.task_id)) {
        map.set(run.task_id, run);
      }
    }
    return map;
  }, [runs]);

  useEffect(() => {
    const columns = asset?.schema_info.columns ?? [];
    setMappingRows(
      columns.map((column, index) => ({
        key: `${column.name}-${index}`,
        target: column.name,
        source: column.name,
      })),
    );
  }, [asset]);

  const filteredSources = useMemo(() => {
    const keyword = sourceSearch.trim().toLowerCase();
    return (sources ?? []).filter((source) => {
      if (sourceType && source.type !== sourceType) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      return [source.name, source.host, source.database, source.username]
        .join(" ")
        .toLowerCase()
        .includes(keyword);
    });
  }, [sources, sourceSearch, sourceType]);

  const filteredTasks = useMemo(() => {
    const keyword = taskSearch.trim().toLowerCase();
    return (tasks?.items ?? []).filter((task) => {
      if (taskStatus && task.status !== taskStatus) {
        return false;
      }
      if (taskMode && task.mode !== taskMode) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      return [task.name, task.source_table, task.target_table]
        .join(" ")
        .toLowerCase()
        .includes(keyword);
    });
  }, [tasks, taskSearch, taskStatus, taskMode]);

  const filteredRuns = useMemo(() => {
    const keyword = runSearch.trim().toLowerCase();
    return (runs?.items ?? []).filter((run) => {
      if (runTaskId && run.task_id !== runTaskId) {
        return false;
      }
      if (runStatus && run.status !== runStatus) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      return (taskNames.get(run.task_id) ?? "").toLowerCase().includes(keyword);
    });
  }, [runs, runTaskId, runStatus, runSearch, taskNames]);

  const afterMutation = async () => {
    await Promise.all([refetchSources(), refetchTasks(), refetchRuns()]);
    await refreshAll();
  };

  const createSource = async (values: Record<string, unknown>) => {
    setSourceSaving(true);
    try {
      await apiPost("/datasources", values, token);
      message.success("数据源已创建");
      setSourceOpen(false);
      sourceForm.resetFields();
      await afterMutation();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSourceSaving(false);
    }
  };

  const testSource = async (source: DataSource) => {
    setActionKey(`test-${source.id}`);
    try {
      await apiPost(`/datasources/${source.id}/test`, {}, token);
      message.success(`${source.name} 连接成功`);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "连接失败");
    } finally {
      setActionKey(null);
    }
  };

  const syncSource = async (source: DataSource) => {
    setActionKey(`sync-${source.id}`);
    try {
      const result = await apiPost<{ tables: number; columns: number }>(
        "/catalog/sync",
        { datasource_id: source.id },
        token,
      );
      message.success(`同步完成：${result.tables} 张表 / ${result.columns} 个字段`);
      await afterMutation();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "同步失败");
    } finally {
      setActionKey(null);
    }
  };

  const createTask = async (values: Record<string, unknown>) => {
    setTaskSaving(true);
    try {
      await apiPost("/ingestion/tasks", values, token);
      message.success("采集任务已创建");
      setTaskOpen(false);
      taskForm.resetFields();
      await afterMutation();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setTaskSaving(false);
    }
  };

  const runTask = async (task: IngestionTask) => {
    setActionKey(`run-${task.id}`);
    try {
      await apiPost(`/ingestion/tasks/${task.id}/run`, {}, token);
      message.success(`已触发「${task.name}」，运行状态将自动刷新`);
      await afterMutation();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "触发失败");
    } finally {
      setActionKey(null);
    }
  };

  const previewFile = async (fileAsset: FileAsset) => {
    try {
      const preview = await apiFetch<{ items: Record<string, unknown>[] }>(
        `/ingestion/files/${fileAsset.id}/preview?limit=50`,
        {},
        token,
      );
      setPreviewRows(preview.items);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "预览失败");
    }
  };

  const uploadFile = async (file: File) => {
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const uploaded = await apiUpload<FileAsset>("/ingestion/files", formData, token);
      setAsset(uploaded);
      message.success("上传成功，已识别字段结构");
      await previewFile(uploaded);
      await afterMutation();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "上传失败");
    } finally {
      setUploading(false);
    }
  };

  const openImport = () => {
    if (!asset) {
      return;
    }
    importForm.setFieldsValue({ target_table: suggestTargetTable(asset.filename) });
    setImportOpen(true);
  };

  const importFile = async (values: { target_table: string }) => {
    if (!asset) {
      return;
    }
    const mapping: Record<string, string> = {};
    for (const row of mappingRows) {
      const target = row.target.trim();
      if (!target && !row.source) {
        continue;
      }
      if (!target) {
        message.error("字段映射中存在空的目标字段");
        return;
      }
      if (!row.source) {
        message.error(`目标字段「${target}」还没有选择来源字段`);
        return;
      }
      if (mapping[target]) {
        message.error(`目标字段「${target}」重复`);
        return;
      }
      mapping[target] = row.source;
    }
    setImportSaving(true);
    try {
      const result = await apiPost<{ rows_written: number; target_table: string }>(
        `/ingestion/files/${asset.id}/import`,
        { target_table: values.target_table, mapping },
        token,
      );
      message.success(`已导入 ${formatNumber(result.rows_written)} 行到 ${result.target_table}`);
      setImportOpen(false);
      importForm.resetFields();
      setAsset({ ...asset, status: "imported" });
      await afterMutation();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "导入失败");
    } finally {
      setImportSaving(false);
    }
  };

  const previewColumns = useMemo(() => {
    const keys = Array.from(new Set(previewRows.flatMap((row) => Object.keys(row))));
    return keys.map((key) => ({
      title: key,
      dataIndex: key,
      ellipsis: true,
      render: (value: unknown) => (value === null || value === undefined ? "-" : String(value)),
    }));
  }, [previewRows]);

  const sourceColumns: ColumnsType<DataSource> = [
    { title: "名称", dataIndex: "name" },
    {
      title: "类型",
      dataIndex: "type",
      render: (value: string) => <TypeTag value={value} />,
    },
    { title: "地址", render: (_, row) => `${row.host}:${row.port}` },
    { title: "数据库", dataIndex: "database" },
    {
      title: "状态",
      dataIndex: "status",
      render: (value: string) => <StatusTag status={value} />,
    },
    {
      title: "操作",
      key: "actions",
      render: (_, row) => (
        <PermissionGate
          permission="dev:write"
          fallback={<Typography.Text type="secondary">只读</Typography.Text>}
        >
          <Space wrap>
            <Button
              size="small"
              loading={actionKey === `test-${row.id}`}
              onClick={() => testSource(row)}
            >
              测试连接
            </Button>
            <Button
              size="small"
              loading={actionKey === `sync-${row.id}`}
              onClick={() => syncSource(row)}
            >
              同步元数据
            </Button>
          </Space>
        </PermissionGate>
      ),
    },
  ];

  const taskColumns: ColumnsType<IngestionTask> = [
    { title: "任务", dataIndex: "name" },
    { title: "源表", dataIndex: "source_table" },
    { title: "目标表", dataIndex: "target_table" },
    {
      title: "模式",
      dataIndex: "mode",
      render: (value: string) => <TypeTag value={value} />,
    },
    {
      title: "水位字段",
      dataIndex: "watermark_column",
      render: (value: string | null) => value ?? "-",
    },
    {
      title: "最近运行",
      key: "latest_run",
      render: (_, row) => {
        const latest = latestRunByTask.get(row.id);
        return latest ? (
          <Space direction="vertical" size={0}>
            <StatusTag status={latest.status} />
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>
              {formatDateTime(latest.started_at)}
            </Typography.Text>
          </Space>
        ) : (
          "-"
        );
      },
    },
    {
      title: "操作",
      key: "actions",
      render: (_, row) => (
        <PermissionGate
          permission="dev:write"
          fallback={<Typography.Text type="secondary">只读</Typography.Text>}
        >
          <Space wrap>
            <Button
              size="small"
              type="primary"
              loading={actionKey === `run-${row.id}`}
              onClick={() => runTask(row)}
            >
              运行
            </Button>
            <Button
              size="small"
              onClick={() => {
                setRunTaskId(row.id);
                setRunStatus("");
                setRunSearch("");
              }}
            >
              查看运行
            </Button>
          </Space>
        </PermissionGate>
      ),
    },
  ];

  const runColumns: ColumnsType<IngestionRun> = [
    {
      title: "任务",
      dataIndex: "task_id",
      render: (value: string) => taskNames.get(value) ?? value.slice(0, 8),
    },
    {
      title: "状态",
      dataIndex: "status",
      render: (value: string) => <StatusTag status={value} />,
    },
    {
      title: "读取行数",
      dataIndex: "rows_read",
      render: (value: number) => formatNumber(value),
    },
    {
      title: "写入行数",
      dataIndex: "rows_written",
      render: (value: number) => formatNumber(value),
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
        title="数据集成"
        description="接入 MySQL 与 CSV/Excel 文件，配置采集任务并追踪每一次运行。"
        extra={
          <Button
            icon={<ReloadOutlined />}
            loading={sourcesFetching || tasksFetching || runsFetching}
            onClick={() => {
              void refetchSources();
              void refetchTasks();
              void refetchRuns();
            }}
          >
            刷新
          </Button>
        }
      />

      <Card>
        <Tabs
          items={[
            {
              key: "sources",
              label: `数据源 (${sources?.length ?? 0})`,
              children: (
                <>
                  <QueryError error={sourcesError} onRetry={() => refetchSources()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索名称 / 地址 / 数据库"
                      style={{ width: 260 }}
                      onSearch={setSourceSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setSourceSearch("");
                        }
                      }}
                    />
                    <Select
                      allowClear
                      placeholder="类型"
                      style={{ width: 140 }}
                      value={sourceType || undefined}
                      onChange={(value) => setSourceType(value ?? "")}
                      options={[
                        { value: "mysql", label: "MySQL" },
                        { value: "file", label: "文件" },
                      ]}
                    />
                    <PermissionGate permission="dev:write">
                      <Button type="primary" onClick={() => setSourceOpen(true)}>
                        新建数据源
                      </Button>
                    </PermissionGate>
                  </Space>
                  <Table<DataSource>
                    rowKey="id"
                    loading={sourcesLoading}
                    dataSource={filteredSources}
                    columns={sourceColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: <EmptyHint description="暂无数据源，先接入一个 MySQL 数据源。" />,
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 个数据源`,
                    }}
                  />
                </>
              ),
            },
            {
              key: "tasks",
              label: `采集任务 (${tasks?.total ?? 0})`,
              children: (
                <>
                  <QueryError error={tasksError} onRetry={() => refetchTasks()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索任务 / 源表 / 目标表"
                      style={{ width: 280 }}
                      onSearch={setTaskSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setTaskSearch("");
                        }
                      }}
                    />
                    <Select
                      allowClear
                      placeholder="状态"
                      style={{ width: 140 }}
                      value={taskStatus || undefined}
                      onChange={(value) => setTaskStatus(value ?? "")}
                      options={[
                        { value: "active", label: "启用" },
                        { value: "inactive", label: "停用" },
                      ]}
                    />
                    <Select
                      allowClear
                      placeholder="模式"
                      style={{ width: 140 }}
                      value={taskMode || undefined}
                      onChange={(value) => setTaskMode(value ?? "")}
                      options={[
                        { value: "full", label: "全量" },
                        { value: "incremental", label: "增量" },
                      ]}
                    />
                    <PermissionGate permission="dev:write">
                      <Button type="primary" onClick={() => setTaskOpen(true)}>
                        新建采集任务
                      </Button>
                    </PermissionGate>
                  </Space>
                  <Table<IngestionTask>
                    rowKey="id"
                    loading={tasksLoading}
                    dataSource={filteredTasks}
                    columns={taskColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: (
                        <EmptyHint description="暂无采集任务，先创建一个全量或增量任务。" />
                      ),
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 个任务`,
                    }}
                  />
                </>
              ),
            },
            {
              key: "files",
              label: "文件导入",
              children: (
                <Space direction="vertical" size="middle" style={{ width: "100%" }}>
                  <Upload
                    accept=".csv,.xlsx,.xls"
                    showUploadList={false}
                    customRequest={({ file, onSuccess, onError }) => {
                      void (async () => {
                        try {
                          await uploadFile(file as File);
                          onSuccess?.({});
                        } catch (error) {
                          onError?.(error as Error);
                        }
                      })();
                    }}
                  >
                    <Button icon={<UploadOutlined />} loading={uploading}>
                      上传 CSV / Excel
                    </Button>
                  </Upload>
                  {asset ? (
                    <>
                      <Descriptions bordered size="small" column={2} title="文件信息">
                        <Descriptions.Item label="文件名">{asset.filename}</Descriptions.Item>
                        <Descriptions.Item label="大小">
                          {formatBytes(asset.size_bytes)}
                        </Descriptions.Item>
                        <Descriptions.Item label="编码">
                          {asset.encoding ?? asset.schema_info.encoding ?? "-"}
                        </Descriptions.Item>
                        <Descriptions.Item label="行数">
                          {formatNumber(asset.schema_info.row_count)}
                        </Descriptions.Item>
                        <Descriptions.Item label="状态">
                          <StatusTag status={asset.status} />
                        </Descriptions.Item>
                        <Descriptions.Item label="上传人">
                          {asset.uploaded_by ?? "-"}
                        </Descriptions.Item>
                        <Descriptions.Item label="操作" span={2}>
                          <Space>
                            <Button size="small" onClick={() => previewFile(asset)}>
                              重新预览
                            </Button>
                            <PermissionGate permission="dev:write">
                              <Button size="small" type="primary" onClick={openImport}>
                                导入 ODS
                              </Button>
                            </PermissionGate>
                          </Space>
                        </Descriptions.Item>
                      </Descriptions>
                      {previewRows.length > 0 ? (
                        <Table<Record<string, unknown>>
                          rowKey={(_, index) => String(index)}
                          size="small"
                          scroll={{ x: "max-content" }}
                          dataSource={previewRows}
                          pagination={{ pageSize: 10 }}
                          columns={previewColumns}
                        />
                      ) : (
                        <EmptyHint description="暂无可预览的数据行" />
                      )}
                    </>
                  ) : (
                    <Alert
                      message="上传后可预览字段结构、配置字段映射并导入 ODS。"
                      type="info"
                      showIcon
                    />
                  )}
                </Space>
              ),
            },
            {
              key: "runs",
              label: `运行记录 (${runs?.total ?? 0})`,
              children: (
                <>
                  <QueryError error={runsError} onRetry={() => refetchRuns()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索任务名称"
                      style={{ width: 220 }}
                      onSearch={setRunSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setRunSearch("");
                        }
                      }}
                    />
                    <Select
                      allowClear
                      showSearch
                      optionFilterProp="label"
                      placeholder="任务"
                      style={{ width: 220 }}
                      value={runTaskId || undefined}
                      onChange={(value) => setRunTaskId(value ?? "")}
                      options={(tasks?.items ?? []).map((task) => ({
                        value: task.id,
                        label: task.name,
                      }))}
                    />
                    <Select
                      allowClear
                      placeholder="状态"
                      style={{ width: 140 }}
                      value={runStatus || undefined}
                      onChange={(value) => setRunStatus(value ?? "")}
                      options={[
                        { value: "running", label: "运行中" },
                        { value: "succeeded", label: "成功" },
                        { value: "failed", label: "失败" },
                      ]}
                    />
                    <Button
                      icon={<ReloadOutlined />}
                      loading={runsFetching}
                      onClick={() => refetchRuns()}
                    >
                      刷新
                    </Button>
                    {ACTIVE_RUN_STATUSES.some((status) =>
                      (runs?.items ?? []).some((run) => run.status === status),
                    ) ? (
                      <Tag color="processing">运行中任务每 5 秒自动刷新</Tag>
                    ) : null}
                  </Space>
                  <Table<IngestionRun>
                    rowKey="id"
                    dataSource={filteredRuns}
                    columns={runColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: (
                        <EmptyHint description="暂无运行记录，触发一次采集任务后这里会出现记录。" />
                      ),
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 条运行记录`,
                    }}
                  />
                </>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title="新建 MySQL 数据源"
        open={sourceOpen}
        confirmLoading={sourceSaving}
        onOk={() => sourceForm.submit()}
        onCancel={() => setSourceOpen(false)}
        destroyOnHidden
      >
        <Form
          form={sourceForm}
          layout="vertical"
          onFinish={createSource}
          initialValues={{ port: 3306 }}
        >
          <Form.Item
            name="name"
            label="名称"
            rules={[{ required: true, message: "请输入数据源名称" }]}
          >
            <Input placeholder="例如 业务库-合同系统" />
          </Form.Item>
          <Form.Item
            name="host"
            label="主机"
            rules={[{ required: true, message: "请输入主机地址" }]}
          >
            <Input placeholder="127.0.0.1" />
          </Form.Item>
          <Form.Item name="port" label="端口" rules={[{ required: true, message: "请输入端口" }]}>
            <InputNumber min={1} max={65535} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item
            name="database"
            label="数据库"
            rules={[{ required: true, message: "请输入数据库名" }]}
          >
            <Input placeholder="datapivot_source" />
          </Form.Item>
          <Form.Item
            name="username"
            label="用户名"
            rules={[{ required: true, message: "请输入用户名" }]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            name="password"
            label="密码"
            rules={[{ required: true, message: "请输入密码" }]}
          >
            <Input.Password />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新建采集任务"
        open={taskOpen}
        confirmLoading={taskSaving}
        onOk={() => taskForm.submit()}
        onCancel={() => setTaskOpen(false)}
        width={640}
        destroyOnHidden
      >
        <Form
          form={taskForm}
          layout="vertical"
          onFinish={createTask}
          initialValues={{ mode: "full" }}
          onValuesChange={(changed) => {
            if (changed.mode) {
              setTaskModeValue(changed.mode);
            }
          }}
        >
          <Form.Item
            name="name"
            label="任务名称"
            rules={[{ required: true, message: "请输入任务名称" }]}
          >
            <Input placeholder="例如 合同表每日全量" />
          </Form.Item>
          <Form.Item
            name="datasource_id"
            label="数据源"
            rules={[{ required: true, message: "请选择数据源" }]}
          >
            <Select
              placeholder="选择数据源"
              options={(sources ?? []).map((source) => ({
                label: `${source.name} (${source.database})`,
                value: source.id,
              }))}
            />
          </Form.Item>
          <Form.Item
            name="source_table"
            label="源表"
            rules={[{ required: true, message: "请输入源表名" }]}
          >
            <Input placeholder="例如 contract" />
          </Form.Item>
          <Form.Item
            name="target_table"
            label="目标 ODS 表"
            rules={[{ required: true, message: "请输入目标表名" }]}
          >
            <Input placeholder="例如 ods_contract" />
          </Form.Item>
          <Form.Item
            name="mode"
            label="采集模式"
            rules={[{ required: true, message: "请选择采集模式" }]}
          >
            <Select
              options={[
                { label: "全量", value: "full" },
                { label: "增量", value: "incremental" },
              ]}
            />
          </Form.Item>
          <Form.Item
            name="watermark_column"
            label="增量水位字段"
            rules={
              taskModeValue === "incremental"
                ? [{ required: true, message: "增量模式必须填写水位字段" }]
                : []
            }
            extra="增量模式下必填，例如 updated_at"
          >
            <Input placeholder="updated_at" />
          </Form.Item>
          <Form.Item name="schedule_cron" label="调度 Cron" extra="留空表示仅手动运行">
            <AutoComplete
              options={CRON_PRESETS}
              placeholder="例如 0 2 * * *"
              filterOption={(input, option) =>
                String(option?.label ?? "")
                  .toLowerCase()
                  .includes(input.toLowerCase())
              }
            />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="导入文件到 ODS"
        open={importOpen}
        confirmLoading={importSaving}
        onOk={() => importForm.submit()}
        onCancel={() => setImportOpen(false)}
        width={760}
        destroyOnHidden
      >
        <Form form={importForm} layout="vertical" onFinish={importFile}>
          <Form.Item
            name="target_table"
            label="目标表"
            rules={[{ required: true, message: "请输入目标表名" }]}
          >
            <Input placeholder="例如 ods_contract_import" />
          </Form.Item>
          <Typography.Text strong>字段映射</Typography.Text>
          <Typography.Paragraph type="secondary" style={{ marginBottom: 8 }}>
            左侧为目标字段，右侧为文件中的来源字段。默认按同名字段映射，可按需修改。
          </Typography.Paragraph>
          <Table<MappingRow>
            rowKey="key"
            size="small"
            pagination={false}
            dataSource={mappingRows}
            locale={{
              emptyText: <EmptyHint description="未识别到字段，将按同名字段导入。" />,
            }}
            columns={[
              {
                title: "目标字段",
                dataIndex: "target",
                render: (value: string, row, index) => (
                  <Input
                    value={value}
                    placeholder="目标字段名"
                    onChange={(event) => {
                      const next = [...mappingRows];
                      next[index] = { ...row, target: event.target.value };
                      setMappingRows(next);
                    }}
                  />
                ),
              },
              {
                title: "来源字段",
                dataIndex: "source",
                render: (value: string, row, index) => (
                  <Select
                    style={{ width: "100%" }}
                    value={value || undefined}
                    placeholder="选择来源字段"
                    options={(asset?.schema_info.columns ?? []).map((column) => ({
                      value: column.name,
                      label: `${column.name} (${column.dtype})`,
                    }))}
                    onChange={(nextValue) => {
                      const next = [...mappingRows];
                      next[index] = { ...row, source: nextValue };
                      setMappingRows(next);
                    }}
                  />
                ),
              },
            ]}
          />
          {asset?.schema_info.columns?.length ? (
            <Typography.Paragraph type="secondary" style={{ marginTop: 8 }}>
              源字段：
              {asset.schema_info.columns.map((column) => column.name).join("、")}
            </Typography.Paragraph>
          ) : null}
        </Form>
      </Modal>
    </>
  );
}
