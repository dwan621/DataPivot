import { PlusOutlined, PlayCircleOutlined, ReloadOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Col,
  Form,
  Input,
  Modal,
  Row,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Typography,
  message,
} from "antd";
import { useState } from "react";
import { Link } from "react-router-dom";

import { apiDelete, apiPost, useApi } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import { useAuthStore } from "../auth/authStore";

interface Workflow {
  id: string;
  name: string;
  code: string;
  type: string;
  status: string;
}
interface RealtimeTask {
  id: string;
  name: string;
  code: string;
  table_name: string;
  status: string;
}
interface Folder {
  id: string;
  name: string;
  folder_type: string;
  parent_id: string | null;
}
interface ResourceFile {
  id: string;
  name: string;
  folder_id: string | null;
  content: string | null;
}
interface Udf {
  id: string;
  name: string;
  class_name: string;
  status: string;
}
interface ExploreRun {
  id: string;
  sql: string;
  status: string;
  rows: number;
  elapsed_ms: number;
  error: string | null;
}

export function DevelopmentPage() {
  return (
    <>
      <PageHeader title="数据开发" description="离线开发、实时开发、资源库与数据探索。" />
      <Card>
        <Tabs
          items={[
            { key: "offline", label: "离线开发任务", children: <OfflineTab /> },
            { key: "realtime", label: "实时开发任务", children: <RealtimeTab /> },
            { key: "resources", label: "资源库", children: <ResourceTab /> },
            { key: "explore", label: "数据探索", children: <ExploreTab /> },
          ]}
        />
      </Card>
    </>
  );
}

function OfflineTab() {
  const token = useAuthStore((state) => state.accessToken);
  const workflows = useApi<{ items: Workflow[]; total: number }>(
    "/workflows?page_size=200",
  );
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const offline = (workflows.data?.items ?? []).filter(
    (item) => item.type === "offline_dev",
  );

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost(
        "/workflows",
        {
          name: values.name,
          code: values.code,
          type: "offline_dev",
          nodes: [
            {
              node_key: "sql",
              node_type: "sql_script",
              name: "SQL 脚本",
              config: { sql: values.sql || "SELECT 1" },
            },
          ],
          edges: [],
        },
        token,
      );
      message.success("离线开发任务已创建");
      setOpen(false);
      form.resetFields();
      await workflows.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setOpen(true)}>
          新建离线开发任务
        </Button>
        <Link to="/development/workflows">
          <Button>打开工作流画布</Button>
        </Link>
        <Button icon={<ReloadOutlined />} onClick={() => workflows.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError error={workflows.error} onRetry={() => workflows.refetch()} />
      <Table<Workflow>
        rowKey="id"
        loading={workflows.isLoading}
        dataSource={offline}
        pagination={false}
        columns={[
          { title: "名称", dataIndex: "name" },
          { title: "编码", dataIndex: "code" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Space>
                <Button
                  size="small"
                  icon={<PlayCircleOutlined />}
                  onClick={async () => {
                    try {
                      await apiPost(
                        `/workflows/${row.id}/run`,
                        { params: {} },
                        token,
                      );
                      message.success("已提交执行");
                      await workflows.refetch();
                    } catch (error) {
                      message.error(
                        error instanceof Error ? error.message : "执行失败",
                      );
                    }
                  }}
                >
                  立即执行
                </Button>
                <Link to="/development/workflows">
                  <Button size="small">画布</Button>
                </Link>
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title="新建离线开发任务"
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="sql" label="初始 SQL" initialValue="SELECT 1">
            <Input.TextArea rows={6} style={{ fontFamily: "monospace" }} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function RealtimeTab() {
  const token = useAuthStore((state) => state.accessToken);
  const tasks = useApi<RealtimeTask[]>("/development/realtime-tasks");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost("/development/realtime-tasks", values, token);
      message.success("实时开发任务已创建，并生成视图模型与视图表");
      setOpen(false);
      form.resetFields();
      await tasks.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setOpen(true)}>
          新建实时开发任务
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => tasks.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError error={tasks.error} onRetry={() => tasks.refetch()} />
      <Table<RealtimeTask>
        rowKey="id"
        loading={tasks.isLoading}
        dataSource={tasks.data ?? []}
        pagination={false}
        columns={[
          { title: "名称", dataIndex: "name" },
          { title: "编码", dataIndex: "code" },
          { title: "视图表", dataIndex: "table_name" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Button
                size="small"
                danger
                onClick={async () => {
                  await apiDelete(`/development/realtime-tasks/${row.id}`, token);
                  await tasks.refetch();
                }}
              >
                删除
              </Button>
            ),
          },
        ]}
      />
      <Modal
        title="新建实时开发任务"
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item
            name="table_name"
            label="视图表名"
            rules={[{ required: true }]}
          >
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

function ResourceTab() {
  const token = useAuthStore((state) => state.accessToken);
  const folders = useApi<Folder[]>("/development/resource-folders");
  const files = useApi<ResourceFile[]>("/development/resource-files");
  const udfs = useApi<Udf[]>("/development/udfs");
  const [folderForm] = Form.useForm();
  const [fileForm] = Form.useForm();
  const [udfForm] = Form.useForm();
  const [folderOpen, setFolderOpen] = useState(false);
  const [fileOpen, setFileOpen] = useState(false);
  const [udfOpen, setUdfOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const save = async (
    path: string,
    values: Record<string, unknown>,
    after: () => Promise<void>,
    close: () => void,
  ) => {
    setSaving(true);
    try {
      await apiPost(path, values, token);
      close();
      await after();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Row gutter={[16, 16]}>
      <Col xs={24} lg={8}>
        <Card
          title="资源目录"
          extra={
            <Button
              size="small"
              icon={<PlusOutlined />}
              onClick={() => setFolderOpen(true)}
            >
              新建文件夹
            </Button>
          }
        >
          <QueryError error={folders.error} onRetry={() => folders.refetch()} />
          <Table<Folder>
            rowKey="id"
            size="small"
            dataSource={folders.data ?? []}
            pagination={false}
            columns={[
              { title: "名称", dataIndex: "name" },
              { title: "类型", dataIndex: "folder_type" },
            ]}
          />
        </Card>
      </Col>
      <Col xs={24} lg={16}>
        <Card
          title="脚本资源"
          extra={
            <Space>
              <Button size="small" onClick={() => setFileOpen(true)}>
                新建脚本
              </Button>
              <Button size="small" onClick={() => setUdfOpen(true)}>
                注册 UDF
              </Button>
            </Space>
          }
        >
          <QueryError error={files.error} onRetry={() => files.refetch()} />
          <Table<ResourceFile>
            rowKey="id"
            size="small"
            dataSource={files.data ?? []}
            pagination={false}
            columns={[
              { title: "名称", dataIndex: "name" },
              {
                title: "内容",
                dataIndex: "content",
                ellipsis: true,
                render: (value: string | null) => value ?? "-",
              },
            ]}
          />
          <Typography.Title level={5} style={{ marginTop: 16 }}>
            UDF 函数
          </Typography.Title>
          <Table<Udf>
            rowKey="id"
            size="small"
            dataSource={udfs.data ?? []}
            pagination={false}
            columns={[
              { title: "名称", dataIndex: "name" },
              { title: "类名", dataIndex: "class_name" },
              {
                title: "状态",
                dataIndex: "status",
                render: (value: string) => <Tag>{value}</Tag>,
              },
            ]}
          />
        </Card>
      </Col>
      <Modal
        title="新建文件夹"
        open={folderOpen}
        confirmLoading={saving}
        onOk={() => folderForm.submit()}
        onCancel={() => setFolderOpen(false)}
        destroyOnHidden
      >
        <Form
          form={folderForm}
          layout="vertical"
          onFinish={(values) =>
            save(
              "/development/resource-folders",
              values,
              async () => {
                folderForm.resetFields();
                await folders.refetch();
              },
              () => setFolderOpen(false),
            )
          }
        >
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="folder_type" label="类型" initialValue="script">
            <Select
              options={[
                { value: "script", label: "脚本" },
                { value: "udf", label: "UDF" },
              ]}
            />
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title="新建脚本"
        open={fileOpen}
        confirmLoading={saving}
        onOk={() => fileForm.submit()}
        onCancel={() => setFileOpen(false)}
        destroyOnHidden
      >
        <Form
          form={fileForm}
          layout="vertical"
          onFinish={(values) =>
            save(
              "/development/resource-files",
              values,
              async () => {
                fileForm.resetFields();
                await files.refetch();
              },
              () => setFileOpen(false),
            )
          }
        >
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="folder_id" label="目录">
            <Select
              allowClear
              options={(folders.data ?? []).map((item) => ({
                value: item.id,
                label: item.name,
              }))}
            />
          </Form.Item>
          <Form.Item name="content" label="脚本内容">
            <Input.TextArea rows={8} style={{ fontFamily: "monospace" }} />
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title="注册 UDF"
        open={udfOpen}
        confirmLoading={saving}
        onOk={() => udfForm.submit()}
        onCancel={() => setUdfOpen(false)}
        destroyOnHidden
      >
        <Form
          form={udfForm}
          layout="vertical"
          onFinish={(values) =>
            save(
              "/development/udfs",
              values,
              async () => {
                udfForm.resetFields();
                await udfs.refetch();
              },
              () => setUdfOpen(false),
            )
          }
        >
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="class_name" label="类名" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </Row>
  );
}

function ExploreTab() {
  const token = useAuthStore((state) => state.accessToken);
  const history = useApi<ExploreRun[]>("/development/explorations");
  const [sql, setSql] = useState("SELECT 1");
  const [result, setResult] = useState<{
    columns: string[];
    rows: unknown[][];
    elapsed_ms: number;
  } | null>(null);
  const [running, setRunning] = useState(false);

  const run = async () => {
    setRunning(true);
    try {
      const response = await apiPost<{
        columns: string[];
        rows: unknown[][];
        elapsed_ms: number;
      }>("/development/explore", { sql }, token);
      setResult(response);
      await history.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "执行失败");
    } finally {
      setRunning(false);
    }
  };

  return (
    <>
      <Input.TextArea
        rows={8}
        value={sql}
        onChange={(event) => setSql(event.target.value)}
        style={{ fontFamily: "monospace" }}
      />
      <Space style={{ margin: "12px 0" }}>
        <Button
          type="primary"
          icon={<PlayCircleOutlined />}
          loading={running}
          onClick={run}
        >
          执行
        </Button>
      </Space>
      {result ? (
        <Table
          size="small"
          pagination={false}
          dataSource={result.rows.map((row, index) => ({ key: index, row }))}
          columns={result.columns.map((column, index) => ({
            title: column,
            dataIndex: "row",
            render: (row: unknown[]) => String(row[index] ?? ""),
          }))}
        />
      ) : null}
      <Typography.Title level={5} style={{ marginTop: 16 }}>
        运行历史
      </Typography.Title>
      <Table<ExploreRun>
        rowKey="id"
        size="small"
        dataSource={history.data ?? []}
        pagination={false}
        columns={[
          { title: "SQL", dataIndex: "sql", ellipsis: true },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          { title: "行数", dataIndex: "rows" },
          { title: "耗时(ms)", dataIndex: "elapsed_ms" },
        ]}
      />
    </>
  );
}
