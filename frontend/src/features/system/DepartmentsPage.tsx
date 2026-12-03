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

import type { Department } from "../../api/foundation";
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

function flatten(items: Department[], depth = 0): Array<Department & { depth: number }> {
  return items.flatMap((item) => [
    { ...item, depth },
    ...flatten(item.children ?? [], depth + 1),
  ]);
}

export function DepartmentsPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();
  const tree = useApi<Department[]>("/departments/tree");
  const [form] = Form.useForm();
  const [moveForm] = Form.useForm();
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Department | null>(null);
  const [moving, setMoving] = useState<Department | null>(null);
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
    form.setFieldsValue({ sort_order: 0 });
    setOpen(true);
  };

  const openEdit = (department: Department) => {
    setEditing(department);
    form.resetFields();
    form.setFieldsValue({
      name: department.name,
      code: department.code,
      sort_order: department.sort_order,
      description: department.description,
    });
    setOpen(true);
  };

  const submit = async (values: Record<string, unknown>) => {
    setSaving(true);
    try {
      if (editing) {
        await apiPut(
          `/departments/${editing.id}`,
          {
            name: values.name,
            code: values.code,
            sort_order: values.sort_order,
            description: values.description || null,
          },
          token,
        );
        message.success("部门已更新");
      } else {
        await apiPost(
          "/departments",
          {
            name: values.name,
            code: values.code,
            parent_id: values.parent_id || null,
            sort_order: values.sort_order ?? 0,
            description: values.description || null,
          },
          token,
        );
        message.success("部门已创建");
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

  const submitMove = async (values: Record<string, unknown>) => {
    if (!moving) {
      return;
    }
    setSaving(true);
    try {
      await apiPost(
        `/departments/${moving.id}/move`,
        { parent_id: values.parent_id || null },
        token,
      );
      message.success("部门已移动");
      setMoving(null);
      await tree.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "移动失败");
    } finally {
      setSaving(false);
    }
  };

  const remove = async (department: Department) => {
    try {
      await apiDelete(`/departments/${department.id}`, token);
      message.success("部门已删除");
      await tree.refetch();
      await refreshAll();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "删除失败");
    }
  };

  return (
    <>
      <PageHeader
        title="部门管理"
        description="维护组织架构树；部门是任务、资产、质量问题与审批的归属维度。"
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
              新增部门
            </Button>
          </Space>
        }
      />

      <Card>
        <QueryError error={tree.error} onRetry={() => tree.refetch()} />
        <Table<Department>
          rowKey="id"
          loading={tree.isLoading}
          dataSource={tree.data ?? []}
          pagination={false}
          locale={{ emptyText: <EmptyHint description="暂无部门。" /> }}
          columns={[
            {
              title: "部门名称",
              dataIndex: "name",
              render: (value: string, row) => (
                <Space>
                  <Typography.Text strong>{value}</Typography.Text>
                  {row.children?.length ? <Tag>{row.children.length} 个下级</Tag> : null}
                </Space>
              ),
            },
            {
              title: "编码",
              dataIndex: "code",
              render: (value: string) => <Typography.Text code>{value}</Typography.Text>,
            },
            { title: "路径", dataIndex: "path", ellipsis: true },
            {
              title: "排序",
              dataIndex: "sort_order",
              width: 80,
            },
            {
              title: "操作",
              key: "actions",
              width: 220,
              render: (_: unknown, row) => (
                <Space wrap>
                  <Button size="small" onClick={() => openEdit(row)}>
                    编辑
                  </Button>
                  <Button
                    size="small"
                    onClick={() => {
                      setMoving(row);
                      moveForm.resetFields();
                      moveForm.setFieldsValue({ parent_id: row.parent_id });
                    }}
                  >
                    移动
                  </Button>
                  <Popconfirm
                    title="删除该部门？"
                    description="存在下级部门或用户时会被拒绝。"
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
        title={editing ? "编辑部门" : "新增部门"}
        open={open}
        confirmLoading={saving}
        onOk={() => form.submit()}
        onCancel={() => setOpen(false)}
        destroyOnHidden
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          <Form.Item
            name="name"
            label="部门名称"
            rules={[{ required: true, message: "请输入部门名称" }]}
          >
            <Input placeholder="例如 华东大区" />
          </Form.Item>
          <Form.Item
            name="code"
            label="部门编码"
            rules={[{ required: true, message: "请输入部门编码" }]}
          >
            <Input placeholder="例如 east" />
          </Form.Item>
          {!editing ? (
            <Form.Item name="parent_id" label="上级部门">
              <Select allowClear placeholder="不选则为根部门" options={options} />
            </Form.Item>
          ) : null}
          <Form.Item name="sort_order" label="排序">
            <InputNumber min={0} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={`移动部门 - ${moving?.name ?? ""}`}
        open={Boolean(moving)}
        confirmLoading={saving}
        onOk={() => moveForm.submit()}
        onCancel={() => setMoving(null)}
        destroyOnHidden
      >
        <Form form={moveForm} layout="vertical" onFinish={submitMove}>
          <Form.Item name="parent_id" label="移动到">
            <Select
              allowClear
              placeholder="不选则为根部门"
              options={options.filter((item) => item.value !== moving?.id)}
            />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
