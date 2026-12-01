import { useParams } from "react-router-dom";
import SadarCourtroomApp from "@/sadar_courtroom/App.jsx";

export default function CourtroomPage() {
  const { caseId } = useParams<{ caseId?: string }>();
  return <SadarCourtroomApp initialCaseId={caseId} />;
}
