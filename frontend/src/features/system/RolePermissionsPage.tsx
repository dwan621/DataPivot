import { SaveOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import {
  Button,
  Card,
  Col,
  Empty,
  Row,
  Select,
  Space,
  Tree,
  Typography,
  message,
} from "antd";
import type { DataNode } from "antd/es/tree";
import { useEffect, useMemo, useState } from "react";

import type { FunctionResource, Role } from "../../api/foundation";
import { apiFetch } from "../../api/client";
import { apiPut, useApi, useRefreshAll } from "../../api/hooks";
import { PageHeader } from "../../components/PageHeader";
import { QueryError } from "../../components/QueryFeedback";
import { useAuthStore } from "../auth/authStore";

function toTree(items: FunctionResource[]): DataNode[] {
  return items.map((item) => ({
    key: item.id,
    title: `${item.name} (${item.code})`,
    children: item.children?.length ? toTree(item.children) : undefined,
  }));
}

function allKeys(items: FunctionResource[]): string[] {
  return items.flatMap((item) => [item.id, ...allKeys(item.children ?? [])]);
}

export function RolePermissionsPage() {
  const token = useAuthStore((state) => state.accessToken);
  const refreshAll = useRefreshAll();
  const roles = useApi<{ items: Role[] }>("/roles");
  const resources = useApi<FunctionResource[]>("/function-resources/tree");
  const [roleId, setRoleId] = useState<string>();
  const [checked, setChecked] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!roleId && roles.data?.items.length) {
      setRoleId(roles.data.items[0].id);
    }
  }, [roleId, roles.data]);

  const granted = useQuery({
    queryKey: ["role-function-resources", roleId],
    queryFn: () =>
      apiFetch<FunctionResource[]>(
        `/roles/${roleId}/function-resources`,
        {},
        token,
      ),
    enabled: Boolean(roleId && token),
  });

  useEffect(() => {
    setChecked((granted.data ?? []).map((item) => item.id));
  }, [granted.data]);

  const treeData = useMemo(() => toTree(resources.data ?? []), [resources.data]);
  const currentRole = roles.data?.items.find((role) => role.id === roleId);

  const save = async () => {
    if (!roleId) {
      return;
    }
    setSaving(true);
    try {
      await apiPut(
        `/roles/${roleId}/function-resources`,
        { resource_ids: checked },
        token,
      );
      message.success("功能权限已保存");
      await granted.refetch();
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
        title="权限管理"
        description="按角色授权功能资源；用户拥有多个角色时，权限取并集。"
        extra={
          <Button
            type="primary"
            icon={<SaveOutlined />}
            loading={saving}
            disabled={!roleId}
            onClick={save}
          >
            保存授权
          </Button>
        }
      />

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={7}>
          <Card title="角色">
            <QueryError error={roles.error} onRetry={() => roles.refetch()} />
            <Select
              style={{ width: "100%" }}
              value={roleId}
              onChange={setRoleId}
              options={(roles.data?.items ?? []).map((role) => ({
                value: role.id,
                label: `${role.name} (${role.code})`,
              }))}
            />
            {currentRole ? (
              <Typography.Paragraph type="secondary" style={{ marginTop: 12 }}>
                {currentRole.description ?? "暂无描述"}
              </Typography.Paragraph>
            ) : null}
          </Card>
        </Col>
        <Col xs={24} lg={17}>
          <Card
            title="功能资源"
            extra={
              <Space>
                <Button size="small" onClick={() => setChecked([])}>
                  清空
                </Button>
                <Button
                  size="small"
                  onClick={() => setChecked(allKeys(resources.data ?? []))}
                >
                  全选
                </Button>
              </Space>
            }
          >
            <QueryError error={resources.error} onRetry={() => resources.refetch()} />
            {treeData.length ? (
              <Tree
                checkable
                defaultExpandAll
                treeData={treeData}
                checkedKeys={checked}
                onCheck={(keys) =>
                  setChecked(
                    Array.isArray(keys) ? (keys as string[]) : (keys.checked as string[]),
                  )
                }
              />
            ) : (
              <Empty description="暂无功能资源，请先在功能资源配置中创建。" />
            )}
          </Card>
        </Col>
      </Row>
    </>
  );
}
