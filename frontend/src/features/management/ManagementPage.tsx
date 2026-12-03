import { PlusOutlined, ReloadOutlined } from "@ant-design/icons";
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
  Switch,
  Table,
  Tabs,
  Tag,
  Typography,
  message,
} from "antd";
import { useState } from "react";

import {
  apiDelete,
  apiPost,
  apiPut,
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
  host: string;
  port: number;
  database: string;
  username: string;
  status: string;
}

interface DataLake {
  id: string;
  name: string;
  datasource_id: string;
  type: string;
  description: string | null;
  status: string;
}

interface ArchiveConfig {
  id: string;
  data_lake_id: string | null;
  table_prefix: string;
  retention_days: number;
  enabled: boolean;
}

const SOURCE_TYPES = [
  { value: "mysql", label: "MySQL" },
  { value: "postgresql", label: "PostgreSQL" },
  { value: "oracle", label: "Oracle（演示未接入）" },
  { value: "sqlserver", label: "SQL Server（演示未接入）" },
];

export function ManagementPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();
  const datasources = useApi<DataSource[]>("/datasources");
  const lakes = useApi<DataLake[]>("/data-lakes");
  const archive = useApi<ArchiveConfig>("/global-config/quality-archive");
  const [sourceForm] = Form.useForm();
  const [lakeForm] = Form.useForm();
  const [archiveForm] = Form.useForm();
  const [sourceOpen, setSourceOpen] = useState(false);
  const [editingSource, setEditingSource] = useState<DataSource | null>(null);
  const [lakeOpen, setLakeOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState<string | null>(null);

  const openSource = (source: DataSource | null) => {
    setEditingSource(source);
    sourceForm.resetFields();
    sourceForm.setFieldsValue(
      source
        ? {
            name: source.name,
            type: source.type,
            host: source.host,
            port: source.port,
            database: source.database,
            username: source.username,
          }
        : { type: "mysql", port: 3306 },
    );
    setSourceOpen(true);
  };

  const submitSource = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      if (editingSource) {
        await apiPut(
          `/datasources/${editingSource.id}`,
          {
            name: values.name,
            type: values.type,
            host: values.host,
            port: values.port,
            database: values.database,
            username: values.username,
            ...(values.password ? { password: values.password } : {}),
          },
          token,
        );
        message.success("数据源已更新");
      } else {
        await apiPost(
          "/datasources",
          {
            name: values.name,
            type: values.type,
            host: values.host,
            port: values.port,
            database: values.database,
            username: values.username,
            password: values.password,
          },
          token,
        );
        message.success("数据源已创建");
      }
      setSourceOpen(false);
      await datasources.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const testSource = async (source: DataSource) => {
    setTesting(source.id);
    try {
      await apiPost(`/datasources/${source.id}/test`, {}, token);
      message.success("连接成功");
    } catch (error) {
      message.error(error instanceof Error ? error.message : "连接失败");
    } finally {
      setTesting(null);
    }
  };

  const removeSource = async (source: DataSource) => {
    try {
      await apiDelete(`/datasources/${source.id}`, token);
      message.success("数据源已删除");
      await datasources.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  const submitLake = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPost(
        "/data-lakes",
        {
          name: values.name,
          datasource_id: values.datasource_id,
          description: values.description || null,
        },
        token,
      );
      message.success("数据湖已创建");
      setLakeOpen(false);
      lakeForm.resetFields();
      await lakes.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "创建失败");
    } finally {
      setSaving(false);
    }
  };

  const removeLake = async (lake: DataLake) => {
    try {
      await apiDelete(`/data-lakes/${lake.id}`, token);
      message.success("数据湖已删除");
      await lakes.refetch();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  const saveArchive = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      await apiPut(
        "/global-config/quality-archive",
        {
          enabled: values.enabled,
          data_lake_id: values.data_lake_id || null,
          table_prefix: values.table_prefix,
          retention_days: values.retention_days,
        },
        token,
      );
      message.success("全局配置已保存");
      await archive.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <PageHeader
        title="管理中心"
        description="管理数据源、数据湖与全局配置。"
        extra={
          <Button
            icon={<ReloadOutlined />}
            onClick={() => {
              void datasources.refetch();
              void lakes.refetch();
              void archive.refetch();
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
              key: "datasources",
              label: `数据源 (${datasources.data?.length ?? 0})`,
              children: (
                <>
                  <QueryError
                    error={datasources.error}
                    onRetry={() => datasources.refetch()}
                  />
                  <Space style={{ marginBottom: 16 }}>
                    <Button
                      type="primary"
                      icon={<PlusOutlined />}
                      onClick={() => openSource(null)}
                    >
                      新增数据源
                    </Button>
                  </Space>
                  <Table<DataSource>
                    rowKey="id"
                    loading={datasources.isLoading}
                    dataSource={datasources.data ?? []}
                    pagination={false}
                    columns={[
                      { title: "名称", dataIndex: "name" },
                      {
                        title: "类型",
                        dataIndex: "type",
                        render: (value: string) => <Tag>{value}</Tag>,
                      },
                      {
                        title: "连接",
                        key: "connection",
                        render: (_, row) => `${row.host}:${row.port}/${row.database}`,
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
                            <Button size="small" onClick={() => openSource(row)}>
                              编辑
                            </Button>
                            <Button
                              size="small"
                              loading={testing === row.id}
                              onClick={() => testSource(row)}
                            >
                              测试连接
                            </Button>
                            <Popconfirm
                              title="删除该数据源？"
                              description="被任务或数据湖引用时会被拒绝。"
                              onConfirm={() => removeSource(row)}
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
                </>
              ),
            },
            {
              key: "lakes",
              label: `数据湖 (${lakes.data?.length ?? 0})`,
              children: (
                <>
                  <QueryError
                    error={lakes.error}
                    onRetry={() => lakes.refetch()}
                  />
                  <Space style={{ marginBottom: 16 }}>
                    <Button
                      type="primary"
                      icon={<PlusOutlined />}
                      onClick={() => {
                        lakeForm.resetFields();
                        setLakeOpen(true);
                      }}
                    >
                      添加数据湖
                    </Button>
                  </Space>
                  <Table<DataLake>
                    rowKey="id"
                    loading={lakes.isLoading}
                    dataSource={lakes.data ?? []}
                    pagination={false}
                    columns={[
                      { title: "名称", dataIndex: "name" },
                      {
                        title: "关联数据源",
                        dataIndex: "datasource_id",
                        render: (value: string) =>
                          datasources.data?.find((item) => item.id === value)
                            ?.name ?? value,
                      },
                      { title: "类型", dataIndex: "type" },
                      {
                        title: "描述",
                        dataIndex: "description",
                        render: (value: string | null) => value ?? "-",
                      },
                      {
                        title: "操作",
                        key: "actions",
                        render: (_, row) => (
                          <Popconfirm
                            title="删除该数据湖？"
                            onConfirm={() => removeLake(row)}
                          >
                            <Button size="small" danger>
                              删除
                            </Button>
                          </Popconfirm>
                        ),
                      },
                    ]}
                  />
                </>
              ),
            },
            {
              key: "global",
              label: "全局配置",
              children: (
                <>
                  <QueryError
                    error={archive.error}
                    onRetry={() => archive.refetch()}
                  />
                  <Typography.Paragraph type="secondary">
                    质量错误数据归档：开启后，配置了归档开关的规则会将错误明细写入数据湖。
                  </Typography.Paragraph>
                  <Form
                    form={archiveForm}
                    layout="vertical"
                    style={{ maxWidth: 520 }}
                    initialValues={{
                      enabled: archive.data?.enabled ?? false,
                      data_lake_id: archive.data?.data_lake_id ?? undefined,
                      table_prefix: archive.data?.table_prefix ?? "dq_error",
                      retention_days: archive.data?.retention_days ?? 90,
                    }}
                    onFinish={saveArchive}
                    key={archive.data?.id ?? "archive"}
                  >
                    <Form.Item
                      name="enabled"
                      label="启用质量归档"
                      valuePropName="checked"
                    >
                      <Switch />
                    </Form.Item>
                    <Form.Item name="data_lake_id" label="归档数据湖">
                      <Select
                        allowClear
                        placeholder="选择数据湖"
                        options={(lakes.data ?? []).map((lake) => ({
                          value: lake.id,
                          label: lake.name,
                        }))}
                      />
                    </Form.Item>
                    <Form.Item name="table_prefix" label="归档表前缀">
                      <Input />
                    </Form.Item>
                    <Form.Item name="retention_days" label="保留天数">
                      <InputNumber min={1} max={3650} style={{ width: "100%" }} />
                    </Form.Item>
                    <Button type="primary" htmlType="submit" loading={saving}>
                      保存配置
                    </Button>
                  </Form>
                </>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title={editingSource ? "编辑数据源" : "新增数据源"}
        open={sourceOpen}
        confirmLoading={saving}
        onOk={() => sourceForm.submit()}
        onCancel={() => setSourceOpen(false)}
        destroyOnHidden
      >
        <Form form={sourceForm} layout="vertical" onFinish={submitSource}>
          <Form.Item
            name="name"
            label="名称"
            rules={[{ required: true, message: "请输入名称" }]}
          >
            <Input />
          </Form.Item>
          <Form.Item name="type" label="类型" rules={[{ required: true }]}>
            <Select options={SOURCE_TYPES} />
          </Form.Item>
          <Form.Item
            name="host"
            label="主机"
            rules={[{ required: true, message: "请输入主机" }]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            name="port"
            label="端口"
            rules={[{ required: true, message: "请输入端口" }]}
          >
            <InputNumber min={1} max={65535} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item
            name="database"
            label="数据库"
            rules={[{ required: true, message: "请输入数据库" }]}
          >
            <Input />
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
            label={editingSource ? "密码（留空不修改）" : "密码"}
            rules={
              editingSource ? [] : [{ required: true, message: "请输入密码" }]
            }
          >
            <Input.Password />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title="添加数据湖"
        open={lakeOpen}
        confirmLoading={saving}
        onOk={() => lakeForm.submit()}
        onCancel={() => setLakeOpen(false)}
        destroyOnHidden
      >
        <Form form={lakeForm} layout="vertical" onFinish={submitLake}>
          <Form.Item
            name="name"
            label="连接名称"
            rules={[{ required: true, message: "请输入名称" }]}
          >
            <Input />
          </Form.Item>
          <Form.Item
            name="datasource_id"
            label="数据源"
            rules={[{ required: true, message: "请选择数据源" }]}
          >
            <Select
              options={(datasources.data ?? []).map((source) => ({
                value: source.id,
                label: `${source.name} (${source.type})`,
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
