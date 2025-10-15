import TurndownService from "turndown";
import { gfm } from "turndown-plugin-gfm";

export interface HtmlToMdOptions {
  stripAllStyleTags?: boolean;   // default true
  stripBeehiivWrapper?: boolean; // default true
}

export function htmlToMarkdown(rawHtml: string, opts: HtmlToMdOptions = {}): string {
  const options: Required<HtmlToMdOptions> = {
    stripAllStyleTags: opts.stripAllStyleTags ?? true,
    stripBeehiivWrapper: opts.stripBeehiivWrapper ?? true,
  };

  let html = rawHtml ?? "";

  // Remove Beehiiv’s leading wrapper with <style>…</style>
  if (options.stripBeehiivWrapper) {
    html = html.replace(
      /<div class=['"]beehiiv['"]>\s*<style[\s\S]*?<\/style>\s*/i,
      '<div class="beehiiv">'
    );
  }

  // Strip any remaining <style> blocks anywhere
  if (options.stripAllStyleTags) {
    html = html.replace(/<style[\s\S]*?<\/style>/gi, "");
  }

  const td = new TurndownService({
    headingStyle: "atx",
    codeBlockStyle: "fenced",
    bulletListMarker: "-",
    emDelimiter: "_",
    linkStyle: "inlined",
    hr: "---",
  });
  td.use(gfm);

  return td.turndown(html);
}
