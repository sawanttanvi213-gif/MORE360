"use client";
import { MyWork } from "@/components/my-work";
import { useTitle } from "@/lib/hooks";

export default function MyWorkspace() {
  useTitle("My Workspace");
  return <MyWork />;
}
