import { v4 as randomUUID } from "uuid";
import SimpleRSSFeed from "src/models/SimpleRSSFeed";
import SimpleRSSFeedType from "src/models/SimpleRSSFeedType";

export interface SimpleRSSPluginSettings {
	defaultPath: string;
	defaultTemplate: string;
	autoPull: boolean;
	timeInterval: number;
	feeds: SimpleRSSFeed[];
	feedTypes: SimpleRSSFeedType[];
	convertHtmlToMarkdown: boolean;
	stripBeehiivWrapper: boolean;
	stripAllStyleTags: boolean;
}

export const DEFAULT_SETTINGS: SimpleRSSPluginSettings = {
	defaultPath: "",
	defaultTemplate: `# {{&item.title}}
**Source:** [Open item]({{&item.link}})

{{#item.body_md}}
{{{item.body_md}}}
{{/item.body_md}}

{{^item.body_md}}
{{#item.description}}
{{&item.description}}
{{/item.description}}
{{/item.body_md}}

{{^item.body_md}}
{{^item.description}}
{{&item.body_html}}
{{/item.description}}
{{/item.body_md}}`,
	autoPull: false,
	timeInterval: 60,
	feeds: [],
	convertHtmlToMarkdown: true,
	stripBeehiivWrapper: true,
	stripAllStyleTags: true,
	feedTypes: [
		{
			name: "Youtube",
			feed: ["yt:channelId"],
			item: ["yt:videoId", "yt:channelId", "media:group"],
			id: randomUUID(),
		},
	],
};
