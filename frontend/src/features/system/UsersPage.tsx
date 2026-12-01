import {
  Button,
  Card,
  Checkbox,
  Form,
  Input,
  Modal,
  Select,
  Space,
  Switch,
  Table,
  Tabs,
  Tag,
  message,
} from "antd";
import { useState } from "react";

import { apiPost, apiPut, useApi } from "../../api/hooks";
import { useAuthStore } from "../auth/authStore";

interface User {
  id: string;
  username: string;
  display_name: string;
  email: string | null;
  is_active: boolean;
  roles: string[];
}

interface Role {
  id: string;
  code: string;
  name: string;
  description: string | null;
  permissions: string[];
}

interface Permission {
  id: string;
  code: string;
  name: string;
  type: string;
}

export function UsersPage() {
  const token = useAuthStore((state) => state.accessToken);
  const users = useApi<{ items: User[]; total: number }>("/users?page_size=200");
  const roles = useApi<{ items: Role[] }>("/roles");
  const permissions = useApi<{ items: Permission[] }>("/permissions");

  const [userOpen, setUserOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [resetTarget, setResetTarget] = useState<User | null>(null);
  const [roleOpen, setRoleOpen] = useState(false);
  const [editingRole, setEditingRole] = useState<Role | null>(null);
  const [userForm] = Form.useForm();
  const [resetForm] = Form.useForm();
  const [roleForm] = Form.useForm();

  const refresh = async () => {
    await Promise.all([users.refetch(), roles.refetch()]);
  };

  const openUser = (user: User | null) => {
    setEditingUser(user);
    userForm.resetFields();
    userForm.setFieldsValue(
      user
        ? {
            display_name: user.display_name,
            email: user.email,
            roles: user.roles,
            is_active: user.is_active,
          }
        : { roles: ["viewer"], is_active: true },
    );
    setUserOpen(true);
  };

  const submitUser = async (values: Record<string, unknown>) => {
    try {
      if (editingUser) {
        await apiPut(
          `/users/${editingUser.id}`,
          {
            display_name: values.display_name,
            email: values.email,
            roles: values.roles,
            is_active: values.is_active,
          },
          token,
        );
        message.success("用户已更新");
      } else {
        await apiPost(
          "/users",
          {
            username: values.username,
            password: values.password,
            display_name: values.display_name,
            email: values.email,
            roles: values.roles ?? [],
          },
          token,
        );
        message.success("用户已创建");
      }
      setUserOpen(false);
      await refresh();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    }
  };

  const toggleUser = async (user: User) => {
    try {
      await apiPut(`/users/${user.id}`, { is_active: !user.is_active }, token);
      await refresh();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "操作失败");
    }
  };

  const submitReset = async (values: Record<string, unknown>) => {
    if (!resetTarget) {
      return;
    }
    try {
      await apiPost(
        `/users/${resetTarget.id}/reset-password`,
        { password: values.password },
        token,
      );
      message.success("密码已重置");
      setResetTarget(null);
      resetForm.resetFields();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "重置失败");
    }
  };

  const openRole = (role: Role | null) => {
    setEditingRole(role);
    roleForm.resetFields();
    roleForm.setFieldsValue(
      role
        ? {
            code: role.code,
            name: role.name,
            description: role.description,
            permissions: role.permissions,
          }
        : { permissions: [] },
    );
    setRoleOpen(true);
  };

  const submitRole = async (values: Record<string, unknown>) => {
    try {
      if (editingRole) {
        await apiPut(
          `/roles/${editingRole.id}`,
          {
            name: values.name,
            description: values.description,
            permissions: values.permissions,
          },
          token,
        );
      } else {
        await apiPost(
          "/roles",
          {
            code: values.code,
            name: values.name,
            description: values.description,
            permissions: values.permissions ?? [],
          },
          token,
        );
      }
      message.success("角色已保存");
      setRoleOpen(false);
      await refresh();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    }
  };

  const permissionOptions = (permissions.data?.items ?? []).map((permission) => ({
    label: `${permission.name} (${permission.code})`,
    value: permission.code,
  }));

  return (
    <Card title="用户与角色">
      <Tabs
        items={[
          {
            key: "users",
            label: "用户",
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Button type="primary" onClick={() => openUser(null)}>
                    新建用户
                  </Button>
                </Space>
                <Table<User>
                  rowKey="id"
                  loading={users.isLoading}
                  dataSource={users.data?.items ?? []}
                  columns={[
                    { title: "用户名", dataIndex: "username" },
                    { title: "显示名", dataIndex: "display_name" },
                    { title: "邮箱", dataIndex: "email" },
                    {
                      title: "角色",
                      dataIndex: "roles",
                      render: (value: string[]) => (
                        <Space>
                          {value.map((role) => (
                            <Tag key={role}>{role}</Tag>
                          ))}
                        </Space>
                      ),
                    },
                    {
                      title: "状态",
                      dataIndex: "is_active",
                      render: (value: boolean) => (
                        <Tag color={value ? "green" : "red"}>
                          {value ? "启用" : "禁用"}
                        </Tag>
                      ),
                    },
                    {
                      title: "操作",
                      render: (_, row) => (
                        <Space>
                          <Button size="small" onClick={() => openUser(row)}>
                            编辑
                          </Button>
                          <Button
                            size="small"
                            onClick={() => {
                              setResetTarget(row);
                              resetForm.setFieldsValue({ password: "123456" });
                            }}
                          >
                            重置密码
                          </Button>
                          <Button
                            size="small"
                            danger={row.is_active}
                            onClick={() => toggleUser(row)}
                          >
                            {row.is_active ? "禁用" : "启用"}
                          </Button>
                        </Space>
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
          {
            key: "roles",
            label: "角色",
            children: (
              <>
                <Space style={{ marginBottom: 12 }}>
                  <Button type="primary" onClick={() => openRole(null)}>
                    新建角色
                  </Button>
                </Space>
                <Table<Role>
                  rowKey="id"
                  loading={roles.isLoading}
                  dataSource={roles.data?.items ?? []}
                  columns={[
                    { title: "编码", dataIndex: "code" },
                    { title: "名称", dataIndex: "name" },
                    { title: "描述", dataIndex: "description" },
                    {
                      title: "权限",
                      dataIndex: "permissions",
                      render: (value: string[]) => (
                        <Space wrap>
                          {value.map((code) => (
                            <Tag key={code}>{code}</Tag>
                          ))}
                        </Space>
                      ),
                    },
                    {
                      title: "操作",
                      render: (_, row) => (
                        <Button size="small" onClick={() => openRole(row)}>
                          编辑
                        </Button>
                      ),
                    },
                  ]}
                />
              </>
            ),
          },
        ]}
      />

      <Modal
        title={editingUser ? "编辑用户" : "新建用户"}
        open={userOpen}
        onOk={() => userForm.submit()}
        onCancel={() => setUserOpen(false)}
      >
        <Form form={userForm} layout="vertical" onFinish={submitUser}>
          {!editingUser && (
            <Form.Item name="username" label="用户名" rules={[{ required: true }]}>
              <Input />
            </Form.Item>
          )}
          {!editingUser && (
            <Form.Item name="password" label="初始密码" rules={[{ required: true }]}>
              <Input.Password />
            </Form.Item>
          )}
          <Form.Item name="display_name" label="显示名" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="email" label="邮箱">
            <Input />
          </Form.Item>
          <Form.Item name="roles" label="角色">
            <Select
              mode="multiple"
              options={(roles.data?.items ?? []).map((role) => ({
                value: role.code,
                label: `${role.name} (${role.code})`,
              }))}
            />
          </Form.Item>
          {editingUser && (
            <Form.Item name="is_active" label="启用" valuePropName="checked">
              <Switch />
            </Form.Item>
          )}
        </Form>
      </Modal>

      <Modal
        title={`重置密码 - ${resetTarget?.username ?? ""}`}
        open={Boolean(resetTarget)}
        onOk={() => resetForm.submit()}
        onCancel={() => setResetTarget(null)}
      >
        <Form form={resetForm} layout="vertical" onFinish={submitReset}>
          <Form.Item name="password" label="新密码" rules={[{ required: true }]}>
            <Input.Password />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={editingRole ? "编辑角色" : "新建角色"}
        open={roleOpen}
        onOk={() => roleForm.submit()}
        onCancel={() => setRoleOpen(false)}
        width={640}
      >
        <Form form={roleForm} layout="vertical" onFinish={submitRole}>
          <Form.Item name="code" label="角色编码" rules={[{ required: true }]}>
            <Input disabled={Boolean(editingRole)} />
          </Form.Item>
          <Form.Item name="name" label="角色名称" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input />
          </Form.Item>
          <Form.Item name="permissions" label="权限">
            <Checkbox.Group options={permissionOptions} />
          </Form.Item>
        </Form>
      </Modal>
    </Card>
  );
}
