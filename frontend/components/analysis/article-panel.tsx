import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function ArticlePanel({
  title,
  body,
}: {
  title: string;
  body: string;
}) {
  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle>Original article</CardTitle>
      </CardHeader>
      <CardContent>
        <h2 className="text-base font-medium text-white">{title}</h2>
        <div className="mt-4 max-h-64 overflow-y-auto rounded-lg border border-tf-border bg-tf-bg/50 p-4 text-sm leading-relaxed text-slate-400">
          {body.split("\n\n").map((para, i) => (
            <p key={i} className={i > 0 ? "mt-3" : ""}>
              {para}
            </p>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}