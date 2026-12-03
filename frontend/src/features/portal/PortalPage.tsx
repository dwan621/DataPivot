import { AppstoreOutlined, SettingOutlined } from "@ant-design/icons";
import { Card, Col, Row, Space, Tag, Typography } from "antd";
import { Link } from "react-router-dom";

import { useAuthStore } from "../auth/authStore";

export function PortalPage() {
  const user = useAuthStore((state) => state.user);
  const canAdmin =
    user?.roles.includes("admin") ||
    user?.permissions.includes("system:admin") ||
    user?.permissions.includes("admin:access");
  const activeDepartment = user?.departments.find(
    (department) => department.id === user.active_department_id,
  );

  return (
    <div
      style={{
        minHeight: "100vh",
        padding: "48px 24px",
        background: "linear-gradient(135deg,#0B1F1A 0%,#0F6B5C 100%)",
      }}
    >
      <div style={{ maxWidth: 980, margin: "0 auto" }}>
        <Typography.Title style={{ color: "#fff", marginBottom: 4 }}>
          DataPivot 统一入口
        </Typography.Title>
        <Space style={{ marginBottom: 32 }} wrap>
          <Typography.Text style={{ color: "rgba(255,255,255,0.8)" }}>
            {user?.display_name ?? user?.username}
          </Typography.Text>
          {activeDepartment ? (
            <Tag color="cyan">{activeDepartment.name}</Tag>
          ) : (
            <Tag>未选择部门</Tag>
          )}
        </Space>

        <Row gutter={[20, 20]}>
          <Col xs={24} md={canAdmin ? 12 : 24}>
            <Link to="/workbench">
              <Card hoverable style={{ minHeight: 180 }}>
                <Space direction="vertical" size={12}>
                  <AppstoreOutlined style={{ fontSize: 32, color: "#0F6B5C" }} />
                  <Typography.Title level={4} style={{ margin: 0 }}>
                    数据治理实施平台
                  </Typography.Title>
                  <Typography.Text type="secondary">
                    工作台、数据集成、元数据、规范设计、数据标准、数据质量、数据开发、数据资产与数据服务。
                  </Typography.Text>
                </Space>
              </Card>
            </Link>
          </Col>
          {canAdmin ? (
            <Col xs={24} md={12}>
              <Link to="/admin/users">
                <Card hoverable style={{ minHeight: 180 }}>
                  <Space direction="vertical" size={12}>
                    <SettingOutlined style={{ fontSize: 32, color: "#1677FF" }} />
                    <Typography.Title level={4} style={{ margin: 0 }}>
                      统一大后台
                    </Typography.Title>
                    <Typography.Text type="secondary">
                      用户、角色、部门、功能资源与权限管理，仅超级管理员可进入。
                    </Typography.Text>
                  </Space>
                </Card>
              </Link>
            </Col>
          ) : null}
        </Row>
      </div>
    </div>
  );
}
