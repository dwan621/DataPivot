import {
  CloudUploadOutlined,
  DeleteOutlined,
  PlayCircleOutlined,
  PlusOutlined,
  ReloadOutlined,
  StopOutlined,
} from "@ant-design/icons";
import {
  Button,
  Card,
  Form,
  Input,
  InputNumber,
  Modal,
  Popconfirm,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Typography,
  Upload,
  message,
} from "antd";
import type { UploadFile } from "antd";
import { useMemo, useState } from "react";

import { apiFetch } from "../../api/client";
import {
  apiDelete,
  apiPost,
  apiUpload,
  useApi,
  useRefreshAll,
} from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import { StatusTag } from "../../components/StatusTag";
import { useAuthStore } from "../auth/authStore";

interface DataSource {
  id: string;
  name: string;
  type: string;
}

interface BusinessDomain {
  id: string;
  name: string;
  code: string;
}

interface Workflow {
  id: string;
  name: string;
  code: string;
  type: string;
  status: string;
  business_domain_id: string | null;
  nodes: Array<{
    node_key: string;
    node_type: string;
    config: Record<string, unknown>;
  }>;
}

interface WorkflowRun {
  id: string;
  status: string;
  run_type: string;
  started_at: string | null;
  finished_at: string | null;
  error: string | null;
  node_runs: Array<{
    node_key: string;
    status: string;
    rows_read: number;
    rows_written: number;
  }>;
}

interface FileImportTask {
  id: string;
  name: string;
  code: string;
  target_table: string;
  status: string;
  latest_file_id: string | null;
}

interface FileImportRecord {
  id: string;
  version: number;
  status: string;
  rows_written: number;
  error: string | null;
  created_at: string;
}

interface FileAsset {
  id: string;
  filename: string;
}

export function IntegrationPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();
  const workflows = useApi<{ items: Workflow[]; total: number }>(
    "/workflows?page_size=200",
  );
  const datasources = useApi<DataSource[]>("/datasources");
  const domains = useApi<BusinessDomain[]>("/business-domains");
  const [syncForm] = Form.useForm();
  const [domainForm] = Form.useForm();
  const [syncOpen, setSyncOpen] = useState(false);
  const [syncType, setSyncType] = useState<"offline_sync" | "realtime_sync">(
    "offline_sync",
  );
  const [domainOpen, setDomainOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const grouped = useMemo(
    () => ({
      offline_sync: (workflows.data?.items ?? []).filter(
        (item) => item.type === "offline_sync",
      ),
      realtime_sync: (workflows.data?.items ?? []).filter(
        (item) => item.type === "realtime_sync",
      ),
    }),
    [workflows.data],
  );

  const openSync = (type: "offline_sync" | "realtime_sync") => {
    setSyncType(type);
    syncForm.resetFields();
    syncForm.setFieldsValue({ mode: "full" });
    setSyncOpen(true);
  };

  const createSync = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost(
        "/workflows",
        {
          name: values.name,
          code: values.code,
          type: syncType,
          business_domain_id: values.business_domain_id || null,
          description: values.description || null,
          nodes: [
            {
              node_key: "sync",
              node_type: "data_sync",
              name: syncType === "offline_sync" ? "离线同步" : "实时同步",
              config: {
                datasource_id: values.datasource_id,
                source_table: values.source_table,
                target_table: values.target_table,
                mode: values.mode,
                watermark_column: values.watermark_column || null,
                batch_size: values.batch_size ?? 5000,
              },
            },
          ],
          edges: [],
        },
        token,
      );
      message.success("任务已创建");
      setSyncOpen(false);
      await workflows.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  const runWorkflow = async (workflow: Workflow) => {
    try {
      const run = await apiPost<WorkflowRun>(
        `/workflows/${workflow.id}/run`,
        { params: {} },
        token,
      );
      message.success(`执行完成：${run.status}`);
      await workflows.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "执行失败");
    }
  };

  const startRealtime = async (workflow: Workflow) => {
    try {
      await apiPost(`/workflows/${workflow.id}/realtime/start`, {}, token);
      message.success("实时任务已启动");
      await workflows.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "启动失败");
    }
  };

  const stopRealtime = async (workflow: Workflow) => {
    try {
      await apiPost(`/workflows/${workflow.id}/realtime/stop`, {}, token);
      message.success("实时任务已停止");
      await workflows.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "停止失败");
    }
  };

  const tickRealtime = async (workflow: Workflow) => {
    try {
      const result = await apiPost<{ rows_read: number; rows_written: number }>(
        `/workflows/${workflow.id}/realtime/tick`,
        {},
        token,
      );
      message.success(
        `本批读取 ${result.rows_read} 行，写入 ${result.rows_written} 行`,
      );
    } catch (error) {
      message.error(error instanceof Error ? error.message : "执行失败");
    }
  };

  const removeWorkflow = async (workflow: Workflow) => {
    try {
      await apiDelete(`/workflows/${workflow.id}`, token);
      message.success("任务已删除");
      await workflows.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  const submitDomain = async (values: Record<string, string>) => {
    setSaving(true);
    try {
      await apiPost("/business-domains", values, token);
      message.success("业务板块已创建");
      setDomainOpen(false);
      domainForm.resetFields();
      await domains.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  const syncColumns = [
    { title: "任务名称", dataIndex: "name" },
    {
      title: "编码",
      dataIndex: "code",
      render: (value: string) => <Typography.Text code>{value}</Typography.Text>,
    },
    {
      title: "业务板块",
      dataIndex: "business_domain_id",
      render: (value: string | null) =>
        domains.data?.find((item) => item.id === value)?.name ?? "-",
    },
    {
      title: "状态",
      dataIndex: "status",
      render: (value: string) => <StatusTag status={value} />,
    },
    {
      title: "操作",
      key: "actions",
      render: (_: unknown, row: Workflow) => (
        <Space wrap>
          {row.type === "offline_sync" ? (
            <Button
              size="small"
              icon={<PlayCircleOutlined />}
              onClick={() => runWorkflow(row)}
            >
              立即执行
            </Button>
          ) : (
            <>
              <Button
                size="small"
                icon={<PlayCircleOutlined />}
                onClick={() => startRealtime(row)}
              >
                执行
              </Button>
              <Button
                size="small"
                icon={<StopOutlined />}
                onClick={() => stopRealtime(row)}
              >
                停止
              </Button>
              <Button size="small" onClick={() => tickRealtime(row)}>
                采集一批
              </Button>
            </>
          )}
          <Popconfirm title="删除该任务？" onConfirm={() => removeWorkflow(row)}>
            <Button size="small" danger icon={<DeleteOutlined />} />
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="数据集成"
        description="业务板块、离线同步、实时同步与数据导入。"
        extra={
          <Space>
            <Button
              icon={<ReloadOutlined />}
              onClick={() => {
                void workflows.refetch();
                void datasources.refetch();
                void domains.refetch();
              }}
            >
              刷新
            </Button>
            <Button onClick={() => setDomainOpen(true)}>新增业务板块</Button>
          </Space>
        }
      />

      <Card style={{ marginBottom: 16 }}>
        <Space wrap>
          <Typography.Text strong>业务板块：</Typography.Text>
          {(domains.data ?? []).map((domain) => (
            <Tag key={domain.id} color="blue">
              {domain.name} ({domain.code})
            </Tag>
          ))}
          {!domains.data?.length ? (
            <Typography.Text type="secondary">暂无业务板块</Typography.Text>
          ) : null}
        </Space>
      </Card>

      <Card>
        <Tabs
          items={[
            {
              key: "offline",
              label: `离线同步任务 (${grouped.offline_sync.length})`,
              children: (
                <>
                  <QueryError
                    error={workflows.error}
                    onRetry={() => workflows.refetch()}
                  />
                  <Space style={{ marginBottom: 16 }}>
                    <Button
                      type="primary"
                      icon={<PlusOutlined />}
                      onClick={() => openSync("offline_sync")}
                    >
                      新建离线同步任务
                    </Button>
                  </Space>
                  <Table<Workflow>
                    rowKey="id"
                    loading={workflows.isLoading}
                    dataSource={grouped.offline_sync}
                    columns={syncColumns}
                    pagination={false}
                  />
                </>
              ),
            },
            {
              key: "realtime",
              label: `实时同步任务 (${grouped.realtime_sync.length})`,
              children: (
                <>
                  <QueryError
                    error={workflows.error}
                    onRetry={() => workflows.refetch()}
                  />
                  <Space style={{ marginBottom: 16 }}>
                    <Button
                      type="primary"
                      icon={<PlusOutlined />}
                      onClick={() => openSync("realtime_sync")}
                    >
                      新建实时同步任务
                    </Button>
                  </Space>
                  <Typography.Paragraph type="secondary">
                    实时同步使用微批轮询模拟 CDC：启动后可按“采集一批”或后台轮询累计读写计数。
                  </Typography.Paragraph>
                  <Table<Workflow>
                    rowKey="id"
                    loading={workflows.isLoading}
                    dataSource={grouped.realtime_sync}
                    columns={syncColumns}
                    pagination={false}
                  />
                </>
              ),
            },
            {
              key: "import",
              label: "数据导入",
              children: <FileImportTab />,
            },
          ]}
        />
      </Card>

      <Modal
        title={
          syncType === "offline_sync" ? "新建离线同步任务" : "新建实时同步任务"
        }
        open={syncOpen}
        confirmLoading={saving}
        onOk={() => syncForm.submit()}
        onCancel={() => setSyncOpen(false)}
        width={640}
        destroyOnHidden
      >
        <Form form={syncForm} layout="vertical" onFinish={createSync}>
          <Form.Item name="name" label="任务名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="任务编码" rules={[{ required: true }]}>
            <Input placeholder="例如 sync_contract" />
          </Form.Item>
          <Form.Item name="business_domain_id" label="业务板块">
            <Select
              allowClear
              options={(domains.data ?? []).map((domain) => ({
                value: domain.id,
                label: `${domain.name} (${domain.code})`,
              }))}
            />
          </Form.Item>
          <Form.Item
            name="datasource_id"
            label="数据源"
            rules={[{ required: true }]}
          >
            <Select
              options={(datasources.data ?? []).map((source) => ({
                value: source.id,
                label: `${source.name} (${source.type})`,
              }))}
            />
          </Form.Item>
          <Form.Item name="source_table" label="源表" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item
            name="target_table"
            label="目标表"
            rules={[{ required: true }]}
          >
            <Input placeholder="例如 ods_contract" />
          </Form.Item>
          <Form.Item name="mode" label="同步模式">
            <Select
              options={[
                { value: "full", label: "全量" },
                { value: "incremental", label: "增量" },
              ]}
            />
          </Form.Item>
          <Form.Item name="watermark_column" label="增量水位字段">
            <Input placeholder="增量模式填写，例如 updated_at" />
          </Form.Item>
          <Form.Item name="batch_size" label="批大小">
            <InputNumber min={100} max={100000} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="新增业务板块"
        open={domainOpen}
        confirmLoading={saving}
        onOk={() => domainForm.submit()}
        onCancel={() => setDomainOpen(false)}
        destroyOnHidden
      >
        <Form form={domainForm} layout="vertical" onFinish={submitDomain}>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function FileImportTab() {
  const token = useAuthStore((state) => state.accessToken);
  const tasks = useApi<{ items: FileImportTask[]; total: number }>(
    "/ingestion/file-imports?page_size=200",
  );
  const domains = useApi<BusinessDomain[]>("/business-domains");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [recordsTask, setRecordsTask] = useState<FileImportTask | null>(null);
  const [records, setRecords] = useState<FileImportRecord[]>([]);
  const [recordsOpen, setRecordsOpen] = useState(false);

  const uploadFile = async (): Promise<FileAsset | null> => {
    const file = fileList[0]?.originFileObj;
    if (!file) {
      message.error("请选择文件");
      return null;
    }
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      return await apiUpload<FileAsset>("/ingestion/files", formData, token);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "上传失败");
      return null;
    } finally {
      setUploading(false);
    }
  };

  const createTask = async (values: Record<string, unknown>) => {
    const asset = await uploadFile();
    if (!asset) {
      return;
    }
    try {
      await apiPost(
        "/ingestion/file-imports",
        {
          name: values.name,
          code: values.code,
          target_table: values.target_table,
          file_id: asset.id,
          business_domain_id: values.business_domain_id || null,
        },
        token,
      );
      message.success("导入任务已创建");
      setOpen(false);
      form.resetFields();
      setFileList([]);
      await tasks.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    }
  };

  const importTask = async (task: FileImportTask) => {
    try {
      const record = await apiPost<FileImportRecord>(
        `/ingestion/file-imports/${task.id}/import`,
        {},
        token,
      );
      if (record.status === "succeeded") {
        message.success(`导入完成：${record.rows_written} 行`);
      } else {
        message.error(record.error ?? "导入失败");
      }
      await tasks.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "导入失败");
    }
  };

  const openRecords = async (task: FileImportTask) => {
    setRecordsTask(task);
    try {
      const result = await apiFetch<{ items: FileImportRecord[] }>(
        `/ingestion/file-imports/${task.id}/records`,
        {},
        token,
      );
      setRecords(result.items);
      setRecordsOpen(true);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "加载失败");
    }
  };

  const download = async (record: FileImportRecord) => {
    if (!token) {
      return;
    }
    const response = await fetch(
      `/api/v1/ingestion/file-imports/records/${record.id}/download`,
      { headers: { Authorization: `Bearer ${token}` } },
    );
    if (!response.ok) {
      message.error("下载失败");
      return;
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `import-record-${record.version}`;
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <>
      <QueryError error={tasks.error} onRetry={() => tasks.refetch()} />
      <Space style={{ marginBottom: 16 }}>
        <Button
          type="primary"
          icon={<CloudUploadOutlined />}
          onClick={() => setOpen(true)}
        >
          新建导入任务
        </Button>
      </Space>
      <Table<FileImportTask>
        rowKey="id"
        loading={tasks.isLoading}
        dataSource={tasks.data?.items ?? []}
        pagination={false}
        columns={[
          { title: "任务名称", dataIndex: "name" },
          { title: "编码", dataIndex: "code" },
          { title: "目标表", dataIndex: "target_table" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <StatusTag status={value} />,
          },
          {
            title: "操作",
            key: "actions",
            render: (_: unknown, row) => (
              <Space wrap>
                <Button size="small" onClick={() => importTask(row)}>
                  导入
                </Button>
                <Button size="small" onClick={() => openRecords(row)}>
                  更新记录
                </Button>
              </Space>
            ),
          },
        ]}
      />

      <Modal
        title="新建数据导入任务"
        open={open}
        confirmLoading={uploading}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={createTask}>
          <Form.Item name="name" label="任务名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="任务编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item
            name="target_table"
            label="目标表"
            rules={[{ required: true }]}
          >
            <Input placeholder="例如 ods_project_ledger_file" />
          </Form.Item>
          <Form.Item name="business_domain_id" label="业务板块">
            <Select
              allowClear
              options={(domains.data ?? []).map((domain) => ({
                value: domain.id,
                label: `${domain.name} (${domain.code})`,
              }))}
            />
          </Form.Item>
          <Form.Item label="文件（excel/txt/csv/log）" required>
            <Upload
              beforeUpload={() => false}
              fileList={fileList}
              onChange={({ fileList: next }) => setFileList(next.slice(-1))}
              maxCount={1}
            >
              <Button icon={<CloudUploadOutlined />}>选择文件</Button>
            </Upload>
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`更新记录 - ${recordsTask?.name ?? ""}`}
        open={recordsOpen}
        footer={null}
        onCancel={() => setRecordsOpen(false)}
        width={720}
      >
        <Table<FileImportRecord>
          rowKey="id"
          dataSource={records}
          pagination={false}
          columns={[
            { title: "版本", dataIndex: "version", width: 80 },
            {
              title: "状态",
              dataIndex: "status",
              render: (value: string) => <StatusTag status={value} />,
            },
            { title: "写入行数", dataIndex: "rows_written" },
            {
              title: "时间",
              dataIndex: "created_at",
              render: (value: string) => new Date(value).toLocaleString(),
            },
            {
              title: "操作",
              key: "actions",
              render: (_: unknown, row) => (
                <Button size="small" onClick={() => download(row)}>
                  下载原文件
                </Button>
              ),
            },
          ]}
        />
      </Modal>
    </>
  );
}
