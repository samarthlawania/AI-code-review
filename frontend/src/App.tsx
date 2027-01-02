import { Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { DashboardPage } from "./pages/DashboardPage";
import { FindingsPage } from "./pages/FindingsPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { PullRequestDetailPage } from "./pages/PullRequestDetailPage";
import { RepositoriesPage } from "./pages/RepositoriesPage";
import { RepositoryDetailPage } from "./pages/RepositoryDetailPage";
import { ReviewHistoryPage } from "./pages/ReviewHistoryPage";
import { ReviewPage } from "./pages/ReviewPage";

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<DashboardPage />} />
        <Route path="repositories" element={<RepositoriesPage />} />
        <Route path="repositories/:repositoryId" element={<RepositoryDetailPage />} />
        <Route path="pull-requests/:pullRequestId" element={<PullRequestDetailPage />} />
        <Route path="reviews" element={<ReviewHistoryPage />} />
        <Route path="reviews/:reviewId" element={<ReviewPage />} />
        <Route path="findings" element={<FindingsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
