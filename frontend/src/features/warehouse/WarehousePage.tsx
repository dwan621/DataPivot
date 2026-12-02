import { CopyOutlined, MinusCircleOutlined, PlusOutlined, ReloadOutlined } from "@ant-design/icons";
import { sql } from "@codemirror/lang-sql";
import CodeMirror from "@uiw/react-codemirror";
import {
  Alert,
  Button,
  Card,
  Checkbox,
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
  message,
} from "antd";
import type { ColumnsType } from "antd/es/table";
import { useEffect, useMemo, useState } from "react";

import { apiFetch } from "../../api/client";
import { apiPost, apiPut, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { PermissionGate } from "../../components/PermissionGate";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { StatusTag } from "../../components/StatusTag";
import { formatDateTime, formatNumber } from "../../utils/labels";
import { useAuthStore } from "../auth/authStore";

interface ModelColumn {
  name: string;
  type: string;
  nullable?: boolean;
}

interface WarehouseModel {
  id: string;
  name: string;
  layer: string;
  description: string | null;
  columns: ModelColumn[];
  partition_column: string;
  bucket_count: number;
  status: string;
  owner?: string | null;
  created_at?: string;
}

interface EtlTask {
  id: string;
  name: string;
  target_table: string;
  sql: string;
  schedule_cron: string | null;
  status: string;
  scheduler_workflow_id: string | null;
  created_at?: string;
}

interface QueryResult {
  columns: string[];
  rows: unknown[][];
  sql: string;
}

interface ModelFormValues {
  name: string;
  layer: string;
  description?: string;
  columns: ModelColumn[];
  partition_column: string;
  bucket_count: number;
  owner?: string;
}

const COLUMN_TYPES = [
  "VARCHAR(32)",
  "VARCHAR(64)",
  "VARCHAR(512)",
  "BIGINT",
  "INT",
  "DECIMAL(18,2)",
  "DATE",
  "DATETIME",
  "STRING",
];

const LAYERS = [
  { label: "DWD 明细层", value: "dwd" },
  { label: "DWS 汇总层", value: "dws" },
  { label: "ADS 应用层", value: "ads" },
];

function ResultTable({ result }: { result: QueryResult }) {
  const rows = useMemo(
    () =>
      result.rows.map((row) =>
        Object.fromEntries(result.columns.map((column, index) => [column, row[index]])),
      ),
    [result],
  );
  return (
    <>
      <Typography.Text type="secondary">
        共 {formatNumber(result.rows.length)} 行 × {result.columns.length} 列
      </Typography.Text>
      <Table<Record<string, unknown>>
        rowKey={(_, index) => String(index)}
        size="small"
        scroll={{ x: "max-content" }}
        dataSource={rows}
        pagination={{ pageSize: 10, showSizeChanger: true }}
        columns={result.columns.map((column) => ({
          title: column,
          dataIndex: column,
          ellipsis: true,
          render: (value: unknown) => (value === null || value === undefined ? "-" : String(value)),
        }))}
      />
    </>
  );
}

async function copyText(value: string, successMessage = "已复制") {
  try {
    await navigator.clipboard.writeText(value);
    message.success(successMessage);
  } catch {
    message.error("复制失败，请手动选择文本");
  }
}

export function WarehousePage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();

  const {
    data: models,
    isLoading: modelsLoading,
    isFetching: modelsFetching,
    error: modelsError,
    refetch: refetchModels,
  } = useApi<{ items: WarehouseModel[]; total: number }>("/warehouse/models");
  const {
    data: etlTasks,
    isLoading: etlLoading,
    isFetching: etlFetching,
    error: etlError,
    refetch: refetchEtl,
  } = useApi<{ items: EtlTask[]; total: number }>("/warehouse/etl-tasks");

  const [modelSearch, setModelSearch] = useState("");
  const [modelLayer, setModelLayer] = useState("");
  const [modelStatus, setModelStatus] = useState("");
  const [etlSearch, setEtlSearch] = useState("");
  const [etlStatus, setEtlStatus] = useState("");

  const [modelOpen, setModelOpen] = useState(false);
  const [editingModel, setEditingModel] = useState<WarehouseModel | null>(null);
  const [modelForm] = Form.useForm<ModelFormValues>();
  const [modelSaving, setModelSaving] = useState(false);
  const [ddl, setDdl] = useState<{ title: string; value: string } | null>(null);
  const [tablePreview, setTablePreview] = useState<{
    title: string;
    result: QueryResult;
  } | null>(null);

  const [sqlText, setSqlText] = useState("SELECT 1 AS demo");
  const [sqlLimit, setSqlLimit] = useState(100);
  const [sqlResult, setSqlResult] = useState<QueryResult | null>(null);
  const [sqlError, setSqlError] = useState<string | null>(null);
  const [sqlRunning, setSqlRunning] = useState(false);

  const [etlOpen, setEtlOpen] = useState(false);
  const [etlForm] = Form.useForm<{
    name: string;
    target_table: string;
    schedule_cron?: string;
  }>();
  const [etlSaving, setEtlSaving] = useState(false);
  const [etlSql, setEtlSql] = useState(
    "INSERT INTO dws_project_monthly\nSELECT * FROM dwd_project",
  );
  const [etlSqlView, setEtlSqlView] = useState<EtlTask | null>(null);
  const [actionKey, setActionKey] = useState<string | null>(null);

  useEffect(() => {
    if (!modelOpen) {
      return;
    }
    if (editingModel) {
      modelForm.setFieldsValue({
        name: editingModel.name,
        layer: editingModel.layer,
        description: editingModel.description ?? undefined,
        columns: editingModel.columns,
        partition_column: editingModel.partition_column,
        bucket_count: editingModel.bucket_count,
        owner: editingModel.owner ?? undefined,
      });
    } else {
      modelForm.resetFields();
      modelForm.setFieldsValue({
        layer: "dws",
        partition_column: "stat_month",
        bucket_count: 4,
        columns: [{ name: "project_id", type: "VARCHAR(32)", nullable: false }],
      });
    }
  }, [modelOpen, editingModel, modelForm]);

  const filteredModels = useMemo(() => {
    const keyword = modelSearch.trim().toLowerCase();
    return (models?.items ?? []).filter((model) => {
      if (modelLayer && model.layer !== modelLayer) {
        return false;
      }
      if (modelStatus && model.status !== modelStatus) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      return [model.name, model.description ?? "", model.owner ?? ""]
        .join(" ")
        .toLowerCase()
        .includes(keyword);
    });
  }, [models, modelSearch, modelLayer, modelStatus]);

  const filteredEtl = useMemo(() => {
    const keyword = etlSearch.trim().toLowerCase();
    return (etlTasks?.items ?? []).filter((task) => {
      if (etlStatus && task.status !== etlStatus) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      return [task.name, task.target_table].join(" ").toLowerCase().includes(keyword);
    });
  }, [etlTasks, etlSearch, etlStatus]);

  const openCreate = () => {
    setEditingModel(null);
    setModelOpen(true);
  };

  const openEdit = (model: WarehouseModel) => {
    setEditingModel(model);
    setModelOpen(true);
  };

  const saveModel = async (values: ModelFormValues) => {
    setModelSaving(true);
    try {
      if (editingModel) {
        await apiPut(`/warehouse/models/${editingModel.id}`, values, token);
        message.success("模型已更新");
      } else {
        await apiPost("/warehouse/models", values, token);
        message.success("模型已创建");
      }
      setModelOpen(false);
      setEditingModel(null);
      await refetchModels();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setModelSaving(false);
    }
  };

  const showDdl = async (model: WarehouseModel) => {
    try {
      const result = await apiFetch<{ ddl: string }>(
        `/warehouse/models/${model.id}/ddl`,
        {},
        token,
      );
      setDdl({ title: `${model.name} DDL`, value: result.ddl });
    } catch (error) {
      message.error(error instanceof Error ? error.message : "读取 DDL 失败");
    }
  };

  const createTable = async (model: WarehouseModel) => {
    setActionKey(`create-${model.id}`);
    try {
      const result = await apiPost<{ ddl: string }>(
        `/warehouse/models/${model.id}/create-table`,
        {},
        token,
      );
      setDdl({ title: `${model.name} DDL`, value: result.ddl });
      message.success(`${model.name} 已在 Doris 建表`);
      await refetchModels();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "建表失败");
    } finally {
      setActionKey(null);
    }
  };

  const previewTable = async (model: WarehouseModel) => {
    try {
      const result = await apiFetch<QueryResult>(
        `/warehouse/tables/${encodeURIComponent(model.name)}/preview?limit=100`,
        {},
        token,
      );
      setTablePreview({ title: `${model.name} 预览`, result });
    } catch (error) {
      message.error(error instanceof Error ? error.message : "预览失败");
    }
  };

  const runSql = async () => {
    setSqlRunning(true);
    setSqlError(null);
    try {
      const result = await apiPost<QueryResult>(
        "/warehouse/sql/preview",
        { sql: sqlText, limit: sqlLimit },
        token,
      );
      setSqlResult(result);
    } catch (error) {
      const text = error instanceof Error ? error.message : "SQL 执行失败";
      setSqlError(text);
      message.error(text);
    } finally {
      setSqlRunning(false);
    }
  };

  const saveEtlTask = async (values: {
    name: string;
    target_table: string;
    schedule_cron?: string;
  }) => {
    if (!etlSql.trim()) {
      message.error("请填写 ETL SQL");
      return;
    }
    setEtlSaving(true);
    try {
      await apiPost("/warehouse/etl-tasks", { ...values, sql: etlSql, dependencies: [] }, token);
      message.success("ETL 任务已创建");
      setEtlOpen(false);
      etlForm.resetFields();
      await refetchEtl();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setEtlSaving(false);
    }
  };

  const publishTask = async (task: EtlTask) => {
    setActionKey(`publish-${task.id}`);
    try {
      const workflow = await apiPost<{ id: string; name: string }>(
        `/warehouse/etl-tasks/${task.id}/publish`,
        {},
        token,
      );
      message.success(`已发布到调度：${workflow.name}`);
      await refetchEtl();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "发布失败");
    } finally {
      setActionKey(null);
    }
  };

  const runTask = async (task: EtlTask) => {
    setActionKey(`run-${task.id}`);
    try {
      await apiPost<{ status: string }>(`/warehouse/etl-tasks/${task.id}/run`, {}, token);
      message.success("ETL 任务已触发，可在调度中心查看运行记录");
      await refetchEtl();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "执行失败");
    } finally {
      setActionKey(null);
    }
  };

  const modelColumns: ColumnsType<WarehouseModel> = [
    { title: "表名", dataIndex: "name" },
    {
      title: "分层",
      dataIndex: "layer",
      render: (value: string) => <Tag>{value.toUpperCase()}</Tag>,
    },
    {
      title: "描述",
      dataIndex: "description",
      ellipsis: true,
      render: (value: string | null) => value ?? "-",
    },
    { title: "分区", dataIndex: "partition_column" },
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
          <Button size="small" onClick={() => showDdl(row)}>
            DDL
          </Button>
          <Button size="small" onClick={() => previewTable(row)}>
            预览
          </Button>
          <PermissionGate permission="dev:write">
            <Button size="small" onClick={() => openEdit(row)}>
              编辑
            </Button>
            <Button
              size="small"
              loading={actionKey === `create-${row.id}`}
              onClick={() => createTable(row)}
            >
              {row.status === "created" ? "重新建表" : "建表"}
            </Button>
          </PermissionGate>
        </Space>
      ),
    },
  ];

  const etlColumns: ColumnsType<EtlTask> = [
    { title: "任务", dataIndex: "name" },
    { title: "目标表", dataIndex: "target_table" },
    {
      title: "调度",
      dataIndex: "schedule_cron",
      render: (value: string | null) => value ?? "手动",
    },
    {
      title: "状态",
      dataIndex: "status",
      render: (value: string) => <StatusTag status={value} />,
    },
    {
      title: "创建时间",
      dataIndex: "created_at",
      render: (value: string | undefined) => formatDateTime(value),
    },
    {
      title: "操作",
      key: "actions",
      render: (_, row) => (
        <Space wrap>
          <Button size="small" onClick={() => setEtlSqlView(row)}>
            SQL
          </Button>
          <PermissionGate permission="dev:write">
            <Button
              size="small"
              loading={actionKey === `publish-${row.id}`}
              disabled={Boolean(row.scheduler_workflow_id)}
              onClick={() => publishTask(row)}
            >
              {row.scheduler_workflow_id ? "已发布" : "发布"}
            </Button>
            <Button
              size="small"
              type="primary"
              loading={actionKey === `run-${row.id}`}
              disabled={!row.scheduler_workflow_id}
              onClick={() => runTask(row)}
            >
              运行
            </Button>
          </PermissionGate>
        </Space>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="数仓开发"
        description="按分层建模型、试跑 SQL，并把 ETL 任务发布到调度执行。"
        extra={
          <Button
            icon={<ReloadOutlined />}
            loading={modelsFetching || etlFetching}
            onClick={() => {
              void refetchModels();
              void refetchEtl();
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
              key: "models",
              label: `数仓模型 (${models?.total ?? 0})`,
              children: (
                <>
                  <QueryError error={modelsError} onRetry={() => refetchModels()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索表名 / 描述"
                      style={{ width: 240 }}
                      onSearch={setModelSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setModelSearch("");
                        }
                      }}
                    />
                    <Select
                      allowClear
                      placeholder="分层"
                      style={{ width: 150 }}
                      value={modelLayer || undefined}
                      onChange={(value) => setModelLayer(value ?? "")}
                      options={LAYERS}
                    />
                    <Select
                      allowClear
                      placeholder="状态"
                      style={{ width: 140 }}
                      value={modelStatus || undefined}
                      onChange={(value) => setModelStatus(value ?? "")}
                      options={[
                        { value: "draft", label: "草稿" },
                        { value: "created", label: "已建表" },
                      ]}
                    />
                    <PermissionGate permission="dev:write">
                      <Button type="primary" onClick={openCreate}>
                        新建模型
                      </Button>
                    </PermissionGate>
                  </Space>
                  <Table<WarehouseModel>
                    rowKey="id"
                    loading={modelsLoading}
                    dataSource={filteredModels}
                    columns={modelColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: (
                        <EmptyHint description="暂无数仓模型，先创建一个 DWD/DWS/ADS 表。" />
                      ),
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 个模型`,
                    }}
                  />
                </>
              ),
            },
            {
              key: "sql",
              label: "SQL 工作台",
              children: (
                <Space direction="vertical" size="middle" style={{ width: "100%" }}>
                  <CodeMirror
                    value={sqlText}
                    height="240px"
                    extensions={[sql()]}
                    onChange={setSqlText}
                  />
                  <Space wrap>
                    <Button type="primary" loading={sqlRunning} onClick={runSql}>
                      运行
                    </Button>
                    <span>返回行数</span>
                    <InputNumber
                      min={1}
                      max={500}
                      value={sqlLimit}
                      onChange={(value) => setSqlLimit(value ?? 100)}
                    />
                    <Button icon={<CopyOutlined />} onClick={() => copyText(sqlText, "SQL 已复制")}>
                      复制 SQL
                    </Button>
                  </Space>
                  {sqlError ? (
                    <Alert type="error" showIcon message="SQL 执行失败" description={sqlError} />
                  ) : null}
                  {sqlResult ? (
                    <>
                      <Typography.Paragraph type="secondary" copyable={{ text: sqlResult.sql }}>
                        实际执行：{sqlResult.sql}
                      </Typography.Paragraph>
                      <ResultTable result={sqlResult} />
                    </>
                  ) : (
                    <EmptyHint description="输入只读 SQL 后点击运行，结果会显示在这里。" />
                  )}
                </Space>
              ),
            },
            {
              key: "etl",
              label: `ETL 任务 (${etlTasks?.total ?? 0})`,
              children: (
                <>
                  <QueryError error={etlError} onRetry={() => refetchEtl()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索任务 / 目标表"
                      style={{ width: 240 }}
                      onSearch={setEtlSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setEtlSearch("");
                        }
                      }}
                    />
                    <Select
                      allowClear
                      placeholder="状态"
                      style={{ width: 140 }}
                      value={etlStatus || undefined}
                      onChange={(value) => setEtlStatus(value ?? "")}
                      options={[
                        { value: "draft", label: "草稿" },
                        { value: "published", label: "已发布" },
                      ]}
                    />
                    <PermissionGate permission="dev:write">
                      <Button type="primary" onClick={() => setEtlOpen(true)}>
                        新建 ETL 任务
                      </Button>
                    </PermissionGate>
                  </Space>
                  <Table<EtlTask>
                    rowKey="id"
                    loading={etlLoading}
                    dataSource={filteredEtl}
                    columns={etlColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: <EmptyHint description="暂无 ETL 任务，先创建并发布一个任务。" />,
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
          ]}
        />
      </Card>

      <Modal
        title={editingModel ? "编辑模型" : "新建模型"}
        open={modelOpen}
        confirmLoading={modelSaving}
        onOk={() => modelForm.submit()}
        onCancel={() => {
          setModelOpen(false);
          setEditingModel(null);
        }}
        width={820}
        destroyOnHidden
      >
        <Form form={modelForm} layout="vertical" onFinish={saveModel}>
          <Space size="middle" style={{ display: "flex", flexWrap: "wrap" }}>
            <Form.Item
              name="name"
              label="表名"
              rules={[{ required: true, message: "请输入表名" }]}
              extra="建议与分层前缀一致：dwd_ / dws_ / ads_"
              style={{ flex: 1, minWidth: 260 }}
            >
              <Input placeholder="例如 dws_project_monthly" />
            </Form.Item>
            <Form.Item
              name="layer"
              label="分层"
              rules={[{ required: true, message: "请选择分层" }]}
            >
              <Select style={{ width: 160 }} options={LAYERS} />
            </Form.Item>
            <Form.Item name="bucket_count" label="分桶数">
              <InputNumber min={1} max={64} />
            </Form.Item>
          </Space>
          <Form.Item name="description" label="描述">
            <Input placeholder="说明这张表的业务含义" />
          </Form.Item>
          <Form.Item
            name="partition_column"
            label="分区字段"
            rules={[{ required: true, message: "请输入分区字段" }]}
          >
            <Input placeholder="stat_month" />
          </Form.Item>
          <Typography.Text strong>字段</Typography.Text>
          <Form.List name="columns">
            {(fields, { add, remove }) => (
              <>
                {fields.map(({ key, name, ...restField }) => (
                  <Space key={key} align="baseline" wrap style={{ marginTop: 8 }}>
                    <Form.Item
                      {...restField}
                      name={[name, "name"]}
                      rules={[{ required: true, message: "请填写字段名" }]}
                    >
                      <Input placeholder="字段名" />
                    </Form.Item>
                    <Form.Item
                      {...restField}
                      name={[name, "type"]}
                      rules={[{ required: true, message: "请选择类型" }]}
                    >
                      <Select
                        style={{ width: 170 }}
                        options={COLUMN_TYPES.map((type) => ({ label: type, value: type }))}
                      />
                    </Form.Item>
                    <Form.Item {...restField} name={[name, "nullable"]} valuePropName="checked">
                      <Checkbox>可空</Checkbox>
                    </Form.Item>
                    <MinusCircleOutlined onClick={() => remove(name)} />
                  </Space>
                ))}
                <Button
                  type="dashed"
                  block
                  icon={<PlusOutlined />}
                  onClick={() => add({ name: "", type: "VARCHAR(64)", nullable: true })}
                  style={{ marginTop: 8 }}
                >
                  添加字段
                </Button>
              </>
            )}
          </Form.List>
          <Form.Item name="owner" label="负责人" style={{ marginTop: 16 }}>
            <Input placeholder="例如 engineer" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={ddl?.title ?? "DDL"}
        open={Boolean(ddl)}
        onCancel={() => setDdl(null)}
        width={820}
        footer={
          <Space>
            <Button
              onClick={() => copyText(ddl?.value ?? "", "DDL 已复制")}
              icon={<CopyOutlined />}
            >
              复制 DDL
            </Button>
            <Button type="primary" onClick={() => setDdl(null)}>
              关闭
            </Button>
          </Space>
        }
      >
        <CodeMirror value={ddl?.value ?? ""} height="380px" extensions={[sql()]} editable={false} />
      </Modal>

      <Modal
        title={tablePreview?.title ?? "表预览"}
        open={Boolean(tablePreview)}
        onCancel={() => setTablePreview(null)}
        footer={null}
        width={960}
      >
        {tablePreview ? <ResultTable result={tablePreview.result} /> : null}
      </Modal>

      <Modal
        title={`ETL SQL · ${etlSqlView?.name ?? ""}`}
        open={Boolean(etlSqlView)}
        onCancel={() => setEtlSqlView(null)}
        width={820}
        footer={
          <Space>
            <Button
              icon={<CopyOutlined />}
              onClick={() => copyText(etlSqlView?.sql ?? "", "SQL 已复制")}
            >
              复制 SQL
            </Button>
            <Button type="primary" onClick={() => setEtlSqlView(null)}>
              关闭
            </Button>
          </Space>
        }
      >
        <CodeMirror
          value={etlSqlView?.sql ?? ""}
          height="360px"
          extensions={[sql()]}
          editable={false}
        />
      </Modal>

      <Modal
        title="新建 ETL 任务"
        open={etlOpen}
        confirmLoading={etlSaving}
        onOk={() => etlForm.submit()}
        onCancel={() => setEtlOpen(false)}
        width={820}
        destroyOnHidden
      >
        <Form form={etlForm} layout="vertical" onFinish={saveEtlTask}>
          <Form.Item
            name="name"
            label="任务名称"
            rules={[{ required: true, message: "请输入任务名称" }]}
          >
            <Input placeholder="例如 dws_project_monthly_daily" />
          </Form.Item>
          <Form.Item
            name="target_table"
            label="目标表"
            rules={[{ required: true, message: "请输入目标表" }]}
          >
            <Input placeholder="例如 dws_project_monthly" />
          </Form.Item>
          <Form.Item name="schedule_cron" label="调度 Cron" extra="留空表示仅手动运行">
            <Input placeholder="例如 0 2 * * *" />
          </Form.Item>
          <Typography.Text strong>ETL SQL（INSERT INTO ... SELECT）</Typography.Text>
          <CodeMirror value={etlSql} height="240px" extensions={[sql()]} onChange={setEtlSql} />
        </Form>
      </Modal>
    </>
  );
}
