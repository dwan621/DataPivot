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
  Table,
  Tag,
  Typography,
  message,
} from "antd";
import { useMemo, useState } from "react";

import type { FunctionResource } from "../../api/foundation";
import {
  apiDelete,
  apiPost,
  apiPut,
  useApi,
  useRefreshAll,
} from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { useAuthStore } from "../auth/authStore";

function flatten(
  items: FunctionResource[],
  depth = 0,
): Array<FunctionResource & { depth: number }> {
  return items.flatMap((item) => [
    { ...item, depth },
    ...flatten(item.children ?? [], depth + 1),
  ]);
}

const TYPE_LABELS: Record<string, string> = {
  menu: "菜单",
  button: "按钮",
};

export function FunctionResourcesPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();
  const tree = useApi<FunctionResource[]>("/function-resources/tree");
  const [form] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<FunctionResource | null>(null);
  const [saving, setSaving] = useState(false);

  const options = useMemo(
    () =>
      flatten(tree.data ?? []).map((item) => ({
        value: item.id,
        label: `${"　".repeat(item.depth)}${item.name} (${item.code})`,
      })),
    [tree.data],
  );

  const openCreate = () => {
    setEditing(null);
    form.resetFields();
    form.setFieldsValue({ type: "menu", sort_order: 0 });
    setOpen(true);
  };

  const openEdit = (resource: FunctionResource) => {
    setEditing(resource);
    form.resetFields();
    form.setFieldsValue({
      code: resource.code,
      name: resource.name,
      type: resource.type,
      route: resource.route,
      icon: resource.icon,
      sort_order: resource.sort_order,
    });
    setOpen(true);
  };

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      if (editing) {
        await apiPut(
          `/function-resources/${editing.id}`,
          {
            code: values.code,
            name: values.name,
            type: values.type,
            route: values.route || null,
            icon: values.icon || null,
            sort_order: values.sort_order ?? 0,
          },
          token,
        );
        message.success("功能资源已更新");
      } else {
        await apiPost(
          "/function-resources",
          {
            code: values.code,
            name: values.name,
            type: values.type,
            parent_id: values.parent_id || null,
            route: values.route || null,
            icon: values.icon || null,
            sort_order: values.sort_order ?? 0,
          },
          token,
        );
        message.success("功能资源已创建");
      }
      setOpen(false);
      await tree.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const remove = async (resource: FunctionResource) => {
    try {
      await apiDelete(`/function-resources/${resource.id}`, token);
      message.success("功能资源已删除");
      await tree.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  return (
    <>
      <PageHeader
        title="功能资源配置"
        description="维护菜单与按钮资源树，供角色授权后控制菜单可见性与操作权限。"
        extra={
          <Space>
            <Button
              icon={<ReloadOutlined />}
              loading={tree.isFetching}
              onClick={() => tree.refetch()}
            >
              刷新
            </Button>
            <Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>
              新增资源
            </Button>
          </Space>
        }
      />

      <Card>
        <QueryError error={tree.error} onRetry={() => tree.refetch()} />
        <Table<FunctionResource>
          rowKey="id"
          loading={tree.isLoading}
          dataSource={tree.data ?? []}
          pagination={false}
          locale={{ emptyText: <EmptyHint description="暂无功能资源。" /> }}
          columns={[
            {
              title: "名称",
              dataIndex: "name",
              render: (value: string) => <Typography.Text strong>{value}</Typography.Text>,
            },
            {
              title: "编码",
              dataIndex: "code",
              render: (value: string) => <Typography.Text code>{value}</Typography.Text>,
            },
            {
              title: "类型",
              dataIndex: "type",
              width: 90,
              render: (value: string) => (
                <Tag color={value === "menu" ? "blue" : "default"}>
                  {TYPE_LABELS[value] ?? value}
                </Tag>
              ),
            },
            {
              title: "路由",
              dataIndex: "route",
              render: (value: string | null) => value ?? "-",
            },
            { title: "排序", dataIndex: "sort_order", width: 80 },
            {
              title: "操作",
              key: "actions",
              width: 180,
              render: (_: unknown, row) => (
                <Space wrap>
                  <Button size="small" onClick={() => openEdit(row)}>
                    编辑
                  </Button>
                  <Popconfirm
                    title="删除该功能资源？"
                    description="存在下级或已授权角色时会被拒绝。"
                    onConfirm={() => remove(row)}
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
      </Card>

      <Modal
        title={editing ? "编辑功能资源" : "新增功能资源"}
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item
            name="code"
            label="资源编码"
            rules={[{ required: true, message: "请输入资源编码" }]}
          >
            <Input placeholder="例如 workbench 或 api:submit" />
          </Form.Item>
          <Form.Item
            name="name"
            label="资源名称"
            rules={[{ required: true, message: "请输入资源名称" }]}
          >
            <Input placeholder="例如 工作台" />
          </Form.Item>
          <Form.Item name="type" label="类型" rules={[{ required: true }]}>
            <Select
              options={[
                { value: "menu", label: "菜单" },
                { value: "button", label: "按钮" },
              ]}
            />
          </Form.Item>
          {!editing ? (
            <Form.Item name="parent_id" label="上级资源">
              <Select allowClear placeholder="不选则为一级菜单" options={options} />
            </Form.Item>
          ) : null}
          <Form.Item name="route" label="路由">
            <Input placeholder="/workbench" />
          </Form.Item>
          <Form.Item name="icon" label="图标">
            <Input placeholder="Ant Design 图标名" />
          </Form.Item>
          <Form.Item name="sort_order" label="排序">
            <InputNumber min={0} style={{ width: "100%" }} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
