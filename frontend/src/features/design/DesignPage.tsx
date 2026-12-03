import { PlusOutlined, PlayCircleOutlined, ReloadOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Col,
  Form,
  Input,
  InputNumber,
  Modal,
  Popconfirm,
  Row,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Tree,
  Typography,
  message,
} from "antd";
import { useState } from "react";

import { apiDelete, apiPost, useApi } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import { useAuthStore } from "../auth/authStore";

interface ThemeLayer {
  id: string;
  level: number;
  code: string;
  name: string;
  locked: boolean;
}
interface TableLayer {
  id: string;
  code: string;
  name: string;
  sort_order: number;
  data_lake_id: string | null;
  locked: boolean;
}
interface ThemeDomain {
  id: string;
  parent_id: string | null;
  layer_id: string;
  name: string;
  code: string;
  children: ThemeDomain[];
}
interface Model {
  id: string;
  model_type: string;
  name: string;
  code: string;
  table_name: string | null;
  status: string;
  version: string;
  ddl: string | null;
  attributes: Array<Record<string, unknown>>;
  layer_id: string | null;
}
interface DataTable {
  id: string;
  table_name: string;
  layer: string;
  description: string | null;
  owner: string | null;
  row_count: number;
}

export function DesignPage() {
  return (
    <>
      <PageHeader title="规范设计" description="主题域、表分层、逻辑/物理模型与数据表。" />
      <Card>
        <Tabs
          items={[
            { key: "themes", label: "主题域", children: <ThemeTab /> },
            { key: "layers", label: "表分层", children: <LayerTab /> },
            { key: "models", label: "模型设计", children: <ModelTab /> },
            { key: "tables", label: "数据表", children: <TableTab /> },
          ]}
        />
      </Card>
    </>
  );
}

function ThemeTab() {
  const token = useAuthStore((state) => state.accessToken);
  const layers = useApi<ThemeLayer[]>("/theme-domain-layers");
  const domains = useApi<ThemeDomain[]>("/theme-domains/tree");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [selected, setSelected] = useState<string>();

  const layerOptions = (layers.data ?? []).map((item) => ({
    value: item.id,
    label: `${item.level} · ${item.name} (${item.code})`,
  }));

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost(
        "/theme-domains",
        {
          ...values,
          parent_id: values.parent_id || null,
          attributes: {},
        },
        token,
      );
      message.success("主题域已创建");
      setOpen(false);
      form.resetFields();
      await domains.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Row gutter={[16, 16]}>
      <Col xs={24} lg={8}>
        <Card title="主题域分层" extra={<Tag>系统初始化</Tag>}>
          <QueryError error={layers.error} onRetry={() => layers.refetch()} />
          <Table<ThemeLayer>
            rowKey="id"
            size="small"
            dataSource={layers.data ?? []}
            pagination={false}
            columns={[
              { title: "层级", dataIndex: "level", width: 60 },
              { title: "名称", dataIndex: "name" },
              {
                title: "编码",
                dataIndex: "code",
                render: (value: string) => (
                  <Typography.Text code>{value}</Typography.Text>
                ),
              },
            ]}
          />
        </Card>
      </Col>
      <Col xs={24} lg={16}>
        <Card
          title="主题域设计"
          extra={
            <Button
              type="primary"
              size="small"
              icon={<PlusOutlined />}
              onClick={() => setOpen(true)}
            >
              新增主题域
            </Button>
          }
        >
          <QueryError error={domains.error} onRetry={() => domains.refetch()} />
          <Tree
            treeData={(domains.data ?? []).map((item) => ({
              key: item.id,
              title: `${item.name} (${item.code})`,
              children: (item.children ?? []).map((child) => ({
                key: child.id,
                title: `${child.name} (${child.code})`,
              })),
            }))}
            selectedKeys={selected ? [selected] : []}
            onSelect={(keys) => setSelected(keys[0] as string | undefined)}
          />
          {selected ? (
            <Popconfirm
              title="删除该主题域？"
              onConfirm={async () => {
                try {
                  await apiDelete(`/theme-domains/${selected}`, token);
                  setSelected(undefined);
                  await domains.refetch();
                } catch (error) {
                  message.error(
                    error instanceof Error ? error.message : "删除失败",
                  );
                }
              }}
            >
              <Button danger size="small" style={{ marginTop: 12 }}>
                删除选中主题域
              </Button>
            </Popconfirm>
          ) : null}
        </Card>
      </Col>
      <Modal
        title="新增主题域"
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="layer_id" label="所属层级" rules={[{ required: true }]}>
            <Select options={layerOptions} />
          </Form.Item>
          <Form.Item name="parent_id" label="上级主题域">
            <Select allowClear options={[]} placeholder="暂不支持选择，可留空" />
          </Form.Item>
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
    </Row>
  );
}

function LayerTab() {
  const token = useAuthStore((state) => state.accessToken);
  const layers = useApi<TableLayer[]>("/table-layers");
  const lakes = useApi<Array<{ id: string; name: string }>>("/data-lakes");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [saving, setSaving] = useState(false);

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost("/table-layers", values, token);
      message.success("表分层已创建");
      setOpen(false);
      form.resetFields();
      await layers.refetch();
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
          新增表分层
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => layers.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError error={layers.error} onRetry={() => layers.refetch()} />
      <Table<TableLayer>
        rowKey="id"
        loading={layers.isLoading}
        dataSource={layers.data ?? []}
        pagination={false}
        columns={[
          { title: "编码", dataIndex: "code" },
          { title: "名称", dataIndex: "name" },
          { title: "排序", dataIndex: "sort_order" },
          {
            title: "关联数据湖",
            dataIndex: "data_lake_id",
            render: (value: string | null) =>
              lakes.data?.find((item) => item.id === value)?.name ?? "-",
          },
          {
            title: "状态",
            dataIndex: "locked",
            render: (value: boolean) => <Tag>{value ? "已锁定" : "可编辑"}</Tag>,
          },
        ]}
      />
      <Modal
        title="新增表分层"
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="sort_order" label="排序">
            <InputNumber min={0} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="data_lake_id" label="关联数据湖">
            <Select
              allowClear
              options={(lakes.data ?? []).map((item) => ({
                value: item.id,
                label: item.name,
              }))}
            />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function ModelTab() {
  const token = useAuthStore((state) => state.accessToken);
  const [modelType, setModelType] = useState<"logical" | "physical">("logical");
  const models = useApi<Model[]>(`/design-models?model_type=${modelType}`, [
    "design-models",
    modelType,
  ]);
  const layers = useApi<TableLayer[]>("/table-layers");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [instantiateTarget, setInstantiateTarget] = useState<Model | null>(null);
  const [instantiateForm] = Form.useForm();
  const [saving, setSaving] = useState(false);

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      const parse = (text: unknown) => {
        if (!text) return [];
        return JSON.parse(String(text));
      };
      await apiPost(
        "/design-models",
        {
          model_type: modelType,
          name: values.name,
          code: values.code,
          description: values.description || null,
          layer_id: values.layer_id || null,
          table_name: values.table_name || null,
          attributes: parse(values.attributes_text),
          indexes: parse(values.indexes_text),
          relations: parse(values.relations_text),
        },
        token,
      );
      message.success("模型已创建");
      setOpen(false);
      form.resetFields();
      await models.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  const instantiate = async (values: Record<string, unknown>) => {
    if (!instantiateTarget) return;
    setSaving(true);
    try {
      await apiPost(
        `/design-models/${instantiateTarget.id}/instantiate`,
        values,
        token,
      );
      message.success("已实例化为物理模型");
      setInstantiateTarget(null);
      instantiateForm.resetFields();
      setModelType("physical");
      await models.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "实例化失败");
    } finally {
      setSaving(false);
    }
  };

  const execute = async (model: Model) => {
    try {
      const result = await apiPost<{ table_name: string; registered: boolean }>(
        `/design-models/${model.id}/execute`,
        {},
        token,
      );
      message.success(`已执行建表：${result.table_name}`);
      await models.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "执行失败");
    }
  };

  return (
    <>
      <Space style={{ marginBottom: 16 }}>
        <Select
          value={modelType}
          style={{ width: 140 }}
          onChange={(value) => setModelType(value)}
          options={[
            { value: "logical", label: "逻辑模型" },
            { value: "physical", label: "物理模型" },
          ]}
        />
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setOpen(true)}>
          新增{modelType === "logical" ? "逻辑" : "物理"}模型
        </Button>
        <Button icon={<ReloadOutlined />} onClick={() => models.refetch()}>
          刷新
        </Button>
      </Space>
      <QueryError error={models.error} onRetry={() => models.refetch()} />
      <Table<Model>
        rowKey="id"
        loading={models.isLoading}
        dataSource={models.data ?? []}
        pagination={false}
        columns={[
          { title: "名称", dataIndex: "name" },
          { title: "编码", dataIndex: "code" },
          { title: "表名", dataIndex: "table_name" },
          { title: "版本", dataIndex: "version" },
          {
            title: "状态",
            dataIndex: "status",
            render: (value: string) => <Tag>{value}</Tag>,
          },
          {
            title: "操作",
            key: "actions",
            render: (_, row) => (
              <Space wrap>
                {row.model_type === "logical" ? (
                  <Button
                    size="small"
                    onClick={() => {
                      setInstantiateTarget(row);
                      instantiateForm.setFieldsValue({
                        name: `${row.name}物理模型`,
                        code: `${row.code}_physical`,
                        table_name: row.code,
                        version: "v1",
                      });
                    }}
                  >
                    实例化
                  </Button>
                ) : (
                  <Button
                    size="small"
                    icon={<PlayCircleOutlined />}
                    onClick={() => execute(row)}
                  >
                    执行建表
                  </Button>
                )}
                <Popconfirm
                  title="删除该模型？"
                  onConfirm={async () => {
                    await apiDelete(`/design-models/${row.id}`, token);
                    await models.refetch();
                  }}
                >
                  <Button size="small" danger>
                    删除
                  </Button>
                </Popconfirm>
              </Space>
            ),
          },
        ]}
      />
      <Modal
        title={`新增${modelType === "logical" ? "逻辑" : "物理"}模型`}
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        width={720}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item name="name" label="名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="table_name" label="物理表名">
            <Input />
          </Form.Item>
          <Form.Item name="layer_id" label="表分层">
            <Select
              allowClear
              options={(layers.data ?? []).map((item) => ({
                value: item.id,
                label: `${item.code} · ${item.name}`,
              }))}
            />
          </Form.Item>
          <Form.Item name="attributes_text" label="属性（JSON 数组）" initialValue="[]">
            <Input.TextArea rows={6} style={{ fontFamily: "monospace" }} />
          </Form.Item>
          <Form.Item name="indexes_text" label="索引（JSON 数组）" initialValue="[]">
            <Input.TextArea rows={3} style={{ fontFamily: "monospace" }} />
          </Form.Item>
          <Form.Item name="relations_text" label="关系（JSON 数组）" initialValue="[]">
            <Input.TextArea rows={3} style={{ fontFamily: "monospace" }} />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title={`实例化 - ${instantiateTarget?.name ?? ""}`}
        open={Boolean(instantiateTarget)}
        confirmLoading={saving}
        onOk={() => instantiateForm.submit()}
        onCancel={() => setInstantiateTarget(null)}
        destroyOnHidden
      >
        <Form form={instantiateForm} layout="vertical" onFinish={instantiate}>
          <Form.Item name="name" label="物理模型名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="code" label="编码" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="table_name" label="表名" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="version" label="版本" initialValue="v1">
            <Input />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}

function TableTab() {
  const tables = useApi<{ items: DataTable[]; total: number }>(
    "/data-tables?page_size=200",
  );
  return (
    <>
      <QueryError error={tables.error} onRetry={() => tables.refetch()} />
      <Table<DataTable>
        rowKey="id"
        loading={tables.isLoading}
        dataSource={tables.data?.items ?? []}
        pagination={false}
        columns={[
          { title: "表名", dataIndex: "table_name" },
          { title: "分层", dataIndex: "layer" },
          {
            title: "描述",
            dataIndex: "description",
            render: (value: string | null) => value ?? "-",
          },
          {
            title: "负责人",
            dataIndex: "owner",
            render: (value: string | null) => value ?? "-",
          },
          { title: "行数", dataIndex: "row_count" },
        ]}
      />
    </>
  );
}
