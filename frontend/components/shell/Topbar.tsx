import { GlobalSearch } from "./GlobalSearch";
import { RefreshButton } from "./RefreshButton";

export function Topbar() {
  return (
    <header className="flex h-14 shrink-0 items-center gap-4 border-b border-border-subtle bg-base/80 px-4 backdrop-blur lg:px-6">
      <div className="flex-1">
        <GlobalSearch />
      </div>
      <RefreshButton />
      <div className="grid h-8 w-8 place-items-center rounded-full border border-border-subtle text-xs text-muted">
        IG
      </div>
    </header>
  );
}
