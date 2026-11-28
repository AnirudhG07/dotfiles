require("full-border"):setup()
-- ~/.config/yazi/init.lua
--require("relative-motions"):setup({ show_numbers = "none", show_motion = true })

require("custom-shell"):setup({
	save_history = true,
	history_file = "default",
})
require("git"):setup()
require("copy-file-contents"):setup({
	clipboard_cmd = "default",
	append_char = "\n",
	notification = true,
})

require("mactag"):setup({
	-- Keys used to add or remove tags
	keys = {
		r = "Red",
		o = "Orange",
		y = "Yellow",
		g = "Green",
		b = "Blue",
		p = "Purple",
	},
	-- Colors used to display tags
	colors = {
		Red = "#ee7b70",
		Orange = "#f5bd5c",
		Yellow = "#fbe764",
		Green = "#91fc87",
		Blue = "#5fa3f8",
		Purple = "#cb88f8",
	},
})

-- Bookmarks for whoosh (u g = jump by key, U / u f = fzf). Defined here so they work on every
-- machine (~ paths); places on the external drive / OneDrive only appear where they exist.
-- Ones added with `u a` / `u A` go to plugins/whoosh.yazi/bookmark instead.
local function is_dir(p)
	p = p:gsub("^~", os.getenv("HOME") or "~")
	local ok, _, code = os.rename(p, p)
	return ok or code == 13 -- 13 = permission denied, but it exists
end
local bookmarks = {}
for _, b in ipairs({
	-- everywhere
	{ tag = "dotfiles", path = "~/dotfiles", key = "d" },
	{ tag = "nvim", path = "~/dotfiles/nvim/.config/nvim/lua/anirudh", key = "n" },
	{ tag = "yazi", path = "~/dotfiles/yazi/.config/yazi", key = "y" },
	{ tag = "ghostty", path = "~/dotfiles/ghostty/.config/ghostty", key = "g" },
	{ tag = "nix", path = "~/dotfiles/nix/.config/nix-darwin", key = "N" },
	{ tag = "herdr-app", path = "~/dotfiles/herdr-app/.config/herdr-app", key = "h" },
	{ tag = "Downloads", path = "~/Downloads", key = "D" },
	{ tag = "~/.config", path = "~/.config", key = "c" },
	-- this Mac's drive / OneDrive (skipped where missing)
	{ tag = "Home (drive)", path = "/Volumes/Anirudh", key = "a" },
	{ tag = "IISc", path = "/Volumes/Anirudh/IISc", key = "I" },
	{ tag = "iisc-assignments", path = "/Volumes/Anirudh/IISc/Course_Work", key = "i" },
	{ tag = "sem7", path = "/Volumes/Anirudh/IISc/Course_Work/sem7", key = "s" },
	{ tag = "Books", path = "/Volumes/Anirudh/IISc/Books", key = "b" },
	{ tag = "Lean", path = "/Volumes/Anirudh/IISc/Lean", key = "l" },
	{ tag = "Projects", path = "/Volumes/Anirudh/Projects", key = "p" },
	{ tag = "Coding", path = "/Volumes/Anirudh/Coding", key = "C" },
	{ tag = "ctf", path = "/Volumes/Anirudh/Coding/ctf", key = "t" },
	{ tag = "website", path = "/Volumes/Anirudh/Personal/anirudhg07.github.io", key = "w" },
	{ tag = "OneDrive-IISc", path = "~/OneDrive - Indian Institute of Science", key = "o" },
}) do
	if is_dir(b.path) then
		bookmarks[#bookmarks + 1] = b
	end
end
require("whoosh"):setup({
	-- Configuration bookmarks (cannot be deleted through plugin)
	bookmarks = bookmarks,

	-- Notification settings
	jump_notify = false,

	-- Key generation for auto-assigning bookmark keys
	keys = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",

	-- File path for storing user bookmarks
	path = os.getenv("HOME") .. "/dotfiles/yazi/.config/yazi/plugins/whoosh.yazi/bookmark",

	-- Path truncation in navigation menu
	path_truncate_enabled = false, -- Enable/disable path truncation
	path_max_depth = 3, -- Maximum path depth before truncation

	-- Path truncation in fuzzy search (fzf)
	fzf_path_truncate_enabled = false, -- Enable/disable path truncation in fzf
	fzf_path_max_depth = 5, -- Maximum path depth before truncation in fzf

	-- Long folder name truncation
	path_truncate_long_names_enabled = false, -- Enable in navigation menu
	fzf_path_truncate_long_names_enabled = false, -- Enable in fzf
	path_max_folder_name_length = 20, -- Max length in navigation menu
	fzf_path_max_folder_name_length = 20, -- Max length in fzf

	-- History directory settings
	history_size = 10, -- Number of directories in history (default 10)
	history_fzf_path_truncate_enabled = false, -- Enable/disable path truncation by depth for history
	history_fzf_path_max_depth = 5, -- Maximum path depth before truncation for history (default 5)
	history_fzf_path_truncate_long_names_enabled = false, -- Enable/disable long folder name truncation for history
	history_fzf_path_max_folder_name_length = 30, -- Maximum length for folder names in history (default 30)
})

Status:children_add(function(self)
	local h = self._current.hovered
	if h and h.link_to then
		return " -> " .. tostring(h.link_to)
	else
		return ""
	end
end, 3300, Status.LEFT)

Header:children_add(function()
	if ya.target_family() ~= "unix" then
		return ""
	end
	return ui.Span(ya.user_name() .. "@yazi" .. ":"):fg("blue")
end, 500, Header.LEFT)

Status:children_add(function()
	local h = cx.active.current.hovered
	if not h or ya.target_family() ~= "unix" then
		return ""
	end

	return ui.Line({
		ui.Span(ya.user_name(h.cha.uid) or tostring(h.cha.uid)):fg("magenta"),
		":",
		ui.Span(ya.group_name(h.cha.gid) or tostring(h.cha.gid)):fg("magenta"),
		" ",
	})
end, 500, Status.RIGHT)
