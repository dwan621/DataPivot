import { CopyOutlined, ReloadOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Form,
  Input,
  Modal,
  Popconfirm,
  Space,
  Table,
  Tabs,
  Tag,
  Typography,
  message,
} from "antd";
import { useMemo, useState } from "react";

import { apiDelete, apiPost, apiPut, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { PermissionGate } from "../../components/PermissionGate";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { useAuthStore } from "../auth/authStore";

interface StandardDict {
  id: string;
  code: string;
  name: string;
  description: string | null;
}

interface DictFormValues {
  code: string;
  name: string;
  description?: string;
}

const NAMING_RULES = [
  {
    layer: "ODS",
    prefix: "ods_",
    example: "ods_crm_contract",
    note: "贴源层，保留源系统表名语义；字段与源系统一致。",
  },
  {
    layer: "DWD",
    prefix: "dwd_",
    example: "dwd_project_contract",
    note: "明细层，按业务域 + 实体命名；保留业务过程粒度。",
  },
  {
    layer: "DWS",
    prefix: "dws_",
    example: "dws_project_monthly",
    note: "汇总层，按业务域 + 统计粒度 + 周期命名。",
  },
  {
    layer: "ADS",
    prefix: "ads_",
    example: "ads_project_operation",
    note: "应用层，按主题 + 指标/报表命名，直接服务看板。",
  },
];

async function copyText(value: string, successMessage = "已复制") {
  try {
    await navigator.clipboard.writeText(value);
    message.success(successMessage);
  } catch {
    message.error("复制失败");
  }
}

export function StandardsPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();
  const { data, isLoading, isFetching, error, refetch } =
    useApi<StandardDict[]>("/standards/dicts");

  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<StandardDict | null>(null);
  const [form] = Form.useForm<DictFormValues>();
  const [saving, setSaving] = useState(false);

  const filteredDicts = useMemo(() => {
    const keyword = search.trim().toLowerCase();
    if (!keyword) {
      return data ?? [];
    }
    return (data ?? []).filter((item) =>
      [item.code, item.name, item.description ?? ""].join(" ").toLowerCase().includes(keyword),
    );
  }, [data, search]);

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    setOpen(true);
  };

  const openEdit = (item: StandardDict) => {
    setEditing(item);
    form.setFieldsValue({
      code: item.code,
      name: item.name,
      description: item.description ?? undefined,
    });
    setOpen(true);
  };

  const save = async (values: DictFormValues) => {
    setSaving(true);
    try {
      if (editing) {
        await apiPut(
          `/standards/dicts/${editing.id}`,
          { name: values.name, description: values.description ?? null },
          token,
        );
        message.success("字典已更新");
      } else {
        await apiPost("/standards/dicts", values, token);
        message.success("字典已创建");
      }
      setOpen(false);
      setEditing(null);
      await refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const remove = async (item: StandardDict) => {
    try {
      await apiDelete(`/standards/dicts/${item.id}`, token);
      message.success("字典已删除");
      await refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  return (
    <>
      <PageHeader
        title="数据标准"
        description="维护标准字典与数仓命名规范，作为建模和评审的统一参考。"
        meta={
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            共 {data?.length ?? 0} 个标准字典
          </Typography.Text>
        }
        extra={
          <Button icon={<ReloadOutlined />} loading={isFetching} onClick={() => refetch()}>
            刷新
          </Button>
        }
      />

      <Card>
        <Tabs
          items={[
            {
              key: "dicts",
              label: `标准字典 (${data?.length ?? 0})`,
              children: (
                <>
                  <QueryError error={error} onRetry={() => refetch()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索编码 / 名称 / 说明"
                      style={{ width: 260 }}
                      onSearch={setSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setSearch("");
                        }
                      }}
                    />
                    <PermissionGate permission="governance:write">
                      <Button type="primary" onClick={openCreate}>
                        新建字典
                      </Button>
                    </PermissionGate>
                  </Space>
                  <Table<StandardDict>
                    rowKey="id"
                    loading={isLoading}
                    dataSource={filteredDicts}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: <EmptyHint description="暂无标准字典，先创建一个业务字典。" />,
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 个字典`,
                    }}
                    columns={[
                      {
                        title: "编码",
                        dataIndex: "code",
                        render: (value: string) => (
                          <Space size={4}>
                            <Tag>{value}</Tag>
                            <Button
                              size="small"
                              type="text"
                              icon={<CopyOutlined />}
                              onClick={() => copyText(value, "编码已复制")}
                            />
                          </Space>
                        ),
                      },
                      { title: "名称", dataIndex: "name" },
                      {
                        title: "说明",
                        dataIndex: "description",
                        ellipsis: true,
                        render: (value: string | null) => value ?? "-",
                      },
                      {
                        title: "操作",
                        key: "actions",
                        render: (_, row) => (
                          <PermissionGate
                            permission="governance:write"
                            fallback={<Typography.Text type="secondary">只读</Typography.Text>}
                          >
                            <Space>
                              <Button size="small" onClick={() => openEdit(row)}>
                                编辑
                              </Button>
                              <Popconfirm
                                title="删除该字典？"
                                description="删除后不影响已引用该编码的历史数据。"
                                onConfirm={() => remove(row)}
                              >
                                <Button size="small" danger>
                                  删除
                                </Button>
                              </Popconfirm>
                            </Space>
                          </PermissionGate>
                        ),
                      },
                    ]}
                  />
                </>
              ),
            },
            {
              key: "naming",
              label: "命名规范",
              children: (
                <Space direction="vertical" size="middle" style={{ width: "100%" }}>
                  <Typography.Paragraph type="secondary">
                    命名规范用于评审与建模参考，平台不做强制拦截。表名统一小写
                    snake_case，字段名使用英文单词或通用缩写。
                  </Typography.Paragraph>
                  <Table
                    rowKey="layer"
                    pagination={false}
                    dataSource={NAMING_RULES}
                    columns={[
                      {
                        title: "分层",
                        dataIndex: "layer",
                        render: (value: string) => <Tag>{value}</Tag>,
                      },
                      { title: "前缀", dataIndex: "prefix" },
                      {
                        title: "示例",
                        dataIndex: "example",
                        render: (value: string) => (
                          <Space size={4}>
                            <Typography.Text code>{value}</Typography.Text>
                            <Button
                              size="small"
                              type="text"
                              icon={<CopyOutlined />}
                              onClick={() => copyText(value, "示例已复制")}
                            />
                          </Space>
                        ),
                      },
                      { title: "说明", dataIndex: "note" },
                    ]}
                  />
                  <Card size="small" title="字段规范">
                    <ul style={{ margin: 0, paddingLeft: 20 }}>
                      <li>主键统一以 _id 结尾，类型 VARCHAR(32)；</li>
                      <li>金额字段以 amount / cost / revenue 结尾，类型 DECIMAL(18,2)；</li>
                      <li>日期字段以 _date 结尾，时间字段以 _at 结尾；</li>
                      <li>月度分区字段统一为 stat_month，日期分区为 dt；</li>
                      <li>布尔字段使用 is_ / has_ 前缀。</li>
                    </ul>
                  </Card>
                </Space>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title={editing ? "编辑字典" : "新建字典"}
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => {
          setOpen(false);
          setEditing(null);
        }}
        width={560}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={save}>
          <Form.Item
            name="code"
            label="编码"
            rules={[{ required: true, message: "请输入字典编码" }]}
          >
            <Input placeholder="例如 PROJECT_STATUS" disabled={Boolean(editing)} />
          </Form.Item>
          <Form.Item
            name="name"
            label="名称"
            rules={[{ required: true, message: "请输入字典名称" }]}
          >
            <Input placeholder="例如 项目状态" />
          </Form.Item>
          <Form.Item name="description" label="说明">
            <Input.TextArea rows={3} placeholder="说明字典的使用范围与取值约定" />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
