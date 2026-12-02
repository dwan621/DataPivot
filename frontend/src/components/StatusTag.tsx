import { Tag } from "antd";

import {
  certificationVisual,
  roleColor,
  roleLabel,
  statusVisual,
  typeLabel,
  type TagVisual,
} from "../utils/labels";

export function StatusTag({
  status,
  visual,
}: {
  status: string | null | undefined;
  visual?: TagVisual;
}) {
  const resolved = visual ?? statusVisual(status);
  return <Tag color={resolved.color}>{resolved.label}</Tag>;
}

export function TypeTag({ value }: { value: string | null | undefined }) {
  return <Tag>{typeLabel(value)}</Tag>;
}

export function RoleTag({ role }: { role: string }) {
  return <Tag color={roleColor(role)}>{roleLabel(role)}</Tag>;
}

export function CertificationTag({ value }: { value: string }) {
  const visual = certificationVisual(value);
  return <Tag color={visual.color}>{visual.label}</Tag>;
}
