import { ReloadOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Checkbox,
  Form,
  Input,
  Modal,
  Popconfirm,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Typography,
  message,
} from "antd";
import { useMemo, useState } from "react";

import { apiPost, apiPut, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { EmptyHint, QueryError } from "../../components/QueryFeedback";
import { RoleTag, StatusTag } from "../../components/StatusTag";
import { roleLabel } from "../../utils/labels";
import { useAuthStore } from "../auth/authStore";

interface User {
  id: string;
  username: string;
  display_name: string;
  email: string | null;
  is_active: boolean;
  roles: string[];
  departments: Array<{ id: string; name: string; code: string }>;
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
  const currentUser = useAuthStore((state) => state.user);
  const refreshAll = useRefreshAll();

  const users = useApi<{ items: User[]; total: number }>("/users?page_size=200");
  const roles = useApi<{ items: Role[] }>("/roles");
  const permissions = useApi<{ items: Permission[] }>("/permissions");
  const departments = useApi<Array<{ id: string; name: string; code: string }>>(
    "/departments",
  );

  const [userSearch, setUserSearch] = useState("");
  const [userRole, setUserRole] = useState("");
  const [userStatus, setUserStatus] = useState("");
  const [roleSearch, setRoleSearch] = useState("");

  const [userOpen, setUserOpen] = useState(false);
  const [editingUser, setEditingUser] = useState<User | null>(null);
  const [userSaving, setUserSaving] = useState(false);
  const [resetTarget, setResetTarget] = useState<User | null>(null);
  const [resetSaving, setResetSaving] = useState(false);
  const [roleOpen, setRoleOpen] = useState(false);
  const [editingRole, setEditingRole] = useState<Role | null>(null);
  const [roleSaving, setRoleSaving] = useState(false);
  const [actionKey, setActionKey] = useState<string | null>(null);

  const [userForm] = Form.useForm();
  const [resetForm] = Form.useForm();
  const [roleForm] = Form.useForm();

  const visiblePermissions = useMemo(
    () => (permissions.data?.items ?? []).filter((item) => item.code !== "ai:read"),
    [permissions.data],
  );
  const permissionNames = useMemo(
    () => new Map(visiblePermissions.map((item) => [item.code, item.name])),
    [visiblePermissions],
  );

  const filteredUsers = useMemo(() => {
    const keyword = userSearch.trim().toLowerCase();
    return (users.data?.items ?? []).filter((user) => {
      if (userRole && !user.roles.includes(userRole)) {
        return false;
      }
      if (userStatus === "active" && !user.is_active) {
        return false;
      }
      if (userStatus === "disabled" && user.is_active) {
        return false;
      }
      if (!keyword) {
        return true;
      }
      return [user.username, user.display_name, user.email ?? ""]
        .join(" ")
        .toLowerCase()
        .includes(keyword);
    });
  }, [users.data, userSearch, userRole, userStatus]);

  const filteredRoles = useMemo(() => {
    const keyword = roleSearch.trim().toLowerCase();
    if (!keyword) {
      return roles.data?.items ?? [];
    }
    return (roles.data?.items ?? []).filter((role) =>
      [role.code, role.name, role.description ?? ""].join(" ").toLowerCase().includes(keyword),
    );
  }, [roles.data, roleSearch]);

  const refresh = async () => {
    await Promise.all([users.refetch(), roles.refetch()]);
    await refreshAll();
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
            department_ids: user.departments.map((department) => department.id),
            is_active: user.is_active,
          }
        : { roles: ["viewer"], department_ids: [], is_active: true },
    );
    setUserOpen(true);
  };

  const submitUser = async (values: Record<string, unknown>) => {
    setUserSaving(true);
    try {
      if (editingUser) {
        await apiPut(
          `/users/${editingUser.id}`,
          {
            display_name: values.display_name,
            email: values.email || null,
            roles: values.roles,
            department_ids: values.department_ids ?? [],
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
            email: values.email || null,
            roles: values.roles ?? [],
            department_ids: values.department_ids ?? [],
          },
          token,
        );
        message.success("用户已创建");
      }
      setUserOpen(false);
      await refresh();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "保存失败");
    } finally {
      setUserSaving(false);
    }
  };

  const toggleUser = async (user: User) => {
    setActionKey(`user-${user.id}`);
    try {
      await apiPut(`/users/${user.id}`, { is_active: !user.is_active }, token);
      message.success(user.is_active ? "用户已禁用" : "用户已启用");
      await refresh();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "操作失败");
    } finally {
      setActionKey(null);
    }
  };

  const submitReset = async (values: Record<string, unknown>) => {
    if (!resetTarget) {
      return;
    }
    setResetSaving(true);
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
    } finally {
      setResetSaving(false);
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
    setRoleSaving(true);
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
    } finally {
      setRoleSaving(false);
    }
  };

  const permissionOptions = visiblePermissions.map((permission) => ({
    label: `${permission.name} (${permission.code})`,
    value: permission.code,
  }));

  const userColumns = [
    { title: "用户名", dataIndex: "username" },
    { title: "显示名", dataIndex: "display_name" },
    {
      title: "邮箱",
      dataIndex: "email",
      render: (value: string | null) => value ?? "-",
    },
    {
      title: "角色",
      dataIndex: "roles",
      render: (value: string[]) => (
        <Space wrap size={[4, 4]}>
          {value.map((role) => (
            <RoleTag key={role} role={role} />
          ))}
        </Space>
      ),
    },
    {
      title: "部门",
      dataIndex: "departments",
      render: (value: User["departments"]) => (
        <Space wrap size={[4, 4]}>
          {value.length
            ? value.map((department) => (
                <Tag key={department.id}>{department.name}</Tag>
              ))
            : "-"}
        </Space>
      ),
    },
    {
      title: "状态",
      dataIndex: "is_active",
      render: (value: boolean) => <StatusTag status={value ? "active" : "disabled"} />,
    },
    {
      title: "操作",
      key: "actions",
      render: (_: unknown, row: User) => (
        <Space wrap>
          <Button size="small" onClick={() => openUser(row)}>
            编辑
          </Button>
          <Button
            size="small"
            onClick={() => {
              setResetTarget(row);
              resetForm.resetFields();
            }}
          >
            重置密码
          </Button>
          <Popconfirm
            title={row.is_active ? "禁用该用户？" : "启用该用户？"}
            description={
              row.is_active
                ? "禁用后该用户将无法登录，已登录会话在下次请求时失效。"
                : "启用后该用户可以重新登录。"
            }
            onConfirm={() => toggleUser(row)}
            disabled={row.id === currentUser?.id}
          >
            <Button
              size="small"
              danger={row.is_active}
              loading={actionKey === `user-${row.id}`}
              disabled={row.id === currentUser?.id}
            >
              {row.is_active ? "禁用" : "启用"}
            </Button>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  const roleColumns = [
    {
      title: "编码",
      dataIndex: "code",
      render: (value: string) => <Typography.Text code>{value}</Typography.Text>,
    },
    { title: "名称", dataIndex: "name" },
    {
      title: "描述",
      dataIndex: "description",
      ellipsis: true,
      render: (value: string | null) => value ?? "-",
    },
    {
      title: "权限",
      dataIndex: "permissions",
      render: (value: string[]) => (
        <Space wrap size={[4, 4]}>
          {value.length > 0
            ? value.map((code) => <Tag key={code}>{permissionNames.get(code) ?? code}</Tag>)
            : "-"}
        </Space>
      ),
    },
    {
      title: "操作",
      key: "actions",
      render: (_: unknown, row: Role) => (
        <Button size="small" onClick={() => openRole(row)}>
          编辑
        </Button>
      ),
    },
  ];

  return (
    <>
      <PageHeader
        title="用户与角色"
        description="管理账号、角色与权限分配。角色变更会影响菜单可见性和操作权限。"
        meta={
          <Typography.Text type="secondary" style={{ fontSize: 12 }}>
            共 {users.data?.total ?? 0} 个用户，{roles.data?.items.length ?? 0} 个角色
          </Typography.Text>
        }
        extra={
          <Button
            icon={<ReloadOutlined />}
            loading={users.isFetching || roles.isFetching}
            onClick={() => {
              void users.refetch();
              void roles.refetch();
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
              key: "users",
              label: `用户 (${users.data?.total ?? 0})`,
              children: (
                <>
                  <QueryError error={users.error} onRetry={() => users.refetch()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索用户名 / 显示名 / 邮箱"
                      style={{ width: 280 }}
                      onSearch={setUserSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setUserSearch("");
                        }
                      }}
                    />
                    <Select
                      allowClear
                      placeholder="角色"
                      style={{ width: 170 }}
                      value={userRole || undefined}
                      onChange={(value) => setUserRole(value ?? "")}
                      options={(roles.data?.items ?? []).map((role) => ({
                        value: role.code,
                        label: `${role.name} (${role.code})`,
                      }))}
                    />
                    <Select
                      allowClear
                      placeholder="状态"
                      style={{ width: 130 }}
                      value={userStatus || undefined}
                      onChange={(value) => setUserStatus(value ?? "")}
                      options={[
                        { value: "active", label: "启用" },
                        { value: "disabled", label: "禁用" },
                      ]}
                    />
                    <Button type="primary" onClick={() => openUser(null)}>
                      新建用户
                    </Button>
                  </Space>
                  <Table<User>
                    rowKey="id"
                    loading={users.isLoading}
                    dataSource={filteredUsers}
                    columns={userColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: <EmptyHint description="没有匹配的用户。" />,
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 个用户`,
                    }}
                  />
                </>
              ),
            },
            {
              key: "roles",
              label: `角色 (${roles.data?.items.length ?? 0})`,
              children: (
                <>
                  <QueryError error={roles.error} onRetry={() => roles.refetch()} />
                  <Space wrap style={{ marginBottom: 16 }}>
                    <Input.Search
                      allowClear
                      placeholder="搜索角色编码 / 名称"
                      style={{ width: 240 }}
                      onSearch={setRoleSearch}
                      onChange={(event) => {
                        if (!event.target.value) {
                          setRoleSearch("");
                        }
                      }}
                    />
                    <Button type="primary" onClick={() => openRole(null)}>
                      新建角色
                    </Button>
                  </Space>
                  <Table<Role>
                    rowKey="id"
                    loading={roles.isLoading}
                    dataSource={filteredRoles}
                    columns={roleColumns}
                    scroll={{ x: "max-content" }}
                    locale={{
                      emptyText: <EmptyHint description="没有匹配的角色。" />,
                    }}
                    pagination={{
                      pageSize: 10,
                      showSizeChanger: true,
                      showTotal: (total) => `共 ${total} 个角色`,
                    }}
                  />
                </>
              ),
            },
          ]}
        />
      </Card>

      <Modal
        title={editingUser ? "编辑用户" : "新建用户"}
        open={userOpen}
        confirmLoading={userSaving}
        onOk={() => userForm.submit()}
        onCancel={() => setUserOpen(false)}
        destroyOnHidden
      >
        <Form form={userForm} layout="vertical" onFinish={submitUser}>
          {!editingUser ? (
            <>
              <Form.Item
                name="username"
                label="用户名"
                rules={[
                  { required: true, message: "请输入用户名" },
                  {
                    pattern: /^[a-zA-Z][a-zA-Z0-9_]*$/,
                    message: "使用字母、数字和下划线，并以字母开头",
                  },
                ]}
              >
                <Input placeholder="例如 zhangsan" />
              </Form.Item>
              <Form.Item
                name="password"
                label="初始密码"
                rules={[
                  { required: true, message: "请输入初始密码" },
                  { min: 6, message: "密码至少 6 位" },
                ]}
              >
                <Input.Password placeholder="至少 6 位" />
              </Form.Item>
            </>
          ) : null}
          <Form.Item
            name="display_name"
            label="显示名"
            rules={[{ required: true, message: "请输入显示名" }]}
          >
            <Input placeholder="例如 张三" />
          </Form.Item>
          <Form.Item
            name="email"
            label="邮箱"
            rules={[{ type: "email", message: "请输入合法邮箱" }]}
          >
            <Input placeholder="name@example.com" />
          </Form.Item>
          <Form.Item name="roles" label="角色">
            <Select
              mode="multiple"
              placeholder="选择角色"
              options={(roles.data?.items ?? []).map((role) => ({
                value: role.code,
                label: `${role.name} (${role.code})`,
              }))}
            />
          </Form.Item>
          <Form.Item name="department_ids" label="所属部门">
            <Select
              mode="multiple"
              placeholder="选择部门"
              options={(departments.data ?? []).map((department) => ({
                value: department.id,
                label: `${department.name} (${department.code})`,
              }))}
            />
          </Form.Item>
          {editingUser ? (
            <Form.Item name="is_active" label="启用" valuePropName="checked">
              <Checkbox>允许该用户登录</Checkbox>
            </Form.Item>
          ) : null}
        </Form>
      </Modal>

      <Modal
        title={`重置密码 - ${resetTarget?.username ?? ""}`}
        open={Boolean(resetTarget)}
        confirmLoading={resetSaving}
        onOk={() => resetForm.submit()}
        onCancel={() => setResetTarget(null)}
        destroyOnHidden
      >
        <Form form={resetForm} layout="vertical" onFinish={submitReset}>
          <Form.Item
            name="password"
            label="新密码"
            rules={[
              { required: true, message: "请输入新密码" },
              { min: 6, message: "密码至少 6 位" },
            ]}
          >
            <Input.Password placeholder="至少 6 位" />
          </Form.Item>
        </Form>
      </Modal>

      <Modal
        title={editingRole ? "编辑角色" : "新建角色"}
        open={roleOpen}
        confirmLoading={roleSaving}
        onOk={() => roleForm.submit()}
        onCancel={() => setRoleOpen(false)}
        width={680}
        destroyOnHidden
      >
        <Form form={roleForm} layout="vertical" onFinish={submitRole}>
          <Form.Item
            name="code"
            label="角色编码"
            rules={[{ required: true, message: "请输入角色编码" }]}
          >
            <Input disabled={Boolean(editingRole)} placeholder="例如 auditor" />
          </Form.Item>
          <Form.Item
            name="name"
            label="角色名称"
            rules={[{ required: true, message: "请输入角色名称" }]}
          >
            <Input placeholder="例如 审计员" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input placeholder="说明角色职责" />
          </Form.Item>
          <Form.Item name="permissions" label="权限">
            <Checkbox.Group
              options={permissionOptions}
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
                gap: 8,
              }}
            />
          </Form.Item>
          <Typography.Text type="secondary">
            当前角色：{editingRole ? roleLabel(editingRole.code) : "新角色"}
          </Typography.Text>
        </Form>
      </Modal>
    </>
  );
}
