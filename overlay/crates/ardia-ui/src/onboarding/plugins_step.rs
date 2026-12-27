use ardia_state::settings::SettingsPatch;
use ardia_theme::tokens::space;
use gpui::{AnyElement, Context, IntoElement, ParentElement, SharedString, Styled, Window, div};

use super::OnboardingWindowView;
use super::flow::QuestionId;
use super::parts;
use crate::scale::px;

const SIGN_IN_URL: &str = "@SIGNIN@";
const SIGN_UP_URL: &str = "@SIGNUP@";
pub const WATCH_KEY: &str = "sybaWatch";

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Account {
    #[default]
    SignIn,
    Create,
}

impl Account {
    pub const ALL: [Account; 2] = [Account::SignIn, Account::Create];

    const fn id(self) -> &'static str {
        match self {
            Account::SignIn => "onboarding-syba-sign-in",
            Account::Create => "onboarding-syba-create",
        }
    }

    const fn icon(self) -> &'static str {
        match self {
            Account::SignIn => "person.crop.circle",
            Account::Create => "person.crop.circle.badge.plus",
        }
    }

    const fn title(self) -> &'static str {
        match self {
            Account::SignIn => "I have a SYBA account",
            Account::Create => "I'm new to SYBA",
        }
    }

    const fn action(self) -> &'static str {
        match self {
            Account::SignIn => "Sign in",
            Account::Create => "Create account",
        }
    }

    const fn url(self) -> &'static str {
        match self {
            Account::SignIn => SIGN_IN_URL,
            Account::Create => SIGN_UP_URL,
        }
    }
}

#[derive(Clone, Debug, Default, PartialEq)]
pub struct PluginsStep {
    pub account: Account,
    pub watch: Option<bool>,
}

impl PluginsStep {
    pub fn primary_title(&self) -> &'static str {
        self.account.action()
    }
}

pub fn official_plugin_field(surface: &str, event: &str, name: &str) -> Option<&'static str> {
    let plugin = match name {
        "cli" => 0,
        "ai" => 1,
        _ => 2,
    };
    let fields: [&'static str; 3] = match (surface, event) {
        ("settings", "shown") => [
            "official_plugin_settings_shown_cli",
            "official_plugin_settings_shown_ai",
            "official_plugin_settings_shown_other",
        ],
        ("settings", "installed") => [
            "official_plugin_settings_installed_cli",
            "official_plugin_settings_installed_ai",
            "official_plugin_settings_installed_other",
        ],
        ("settings", "failed") => [
            "official_plugin_settings_failed_cli",
            "official_plugin_settings_failed_ai",
            "official_plugin_settings_failed_other",
        ],
        _ => return None,
    };
    Some(fields[plugin])
}

pub fn note_official_plugin(surface: &str, event: &str, name: &str) {
    if let Some(field) = official_plugin_field(surface, event, name) {
        ardia_telemetry::counts::count(field);
    }
}

fn note(text: &'static str, ink: &parts::Ink) -> gpui::Div {
    div()
        .text_color(ink.subtitle)
        .text_size(px(crate::primitives::tokens::type_size::small()))
        .child(crate::i18n::t(text))
}

impl OnboardingWindowView {
    pub(crate) fn plugins_forward(&mut self, window: &mut Window, cx: &mut Context<Self>) {
        if let Some(watch) = self.plugins_step.watch {
            self.host.dispatch(crate::settings::panes::update_settings(
                SettingsPatch::new().set(WATCH_KEY, watch),
            ));
        }
        self.host.open_syba_account(self.plugins_step.account.url());
        self.confirm(
            QuestionId::Plugins,
            serde_json::Map::new(),
            Vec::new(),
            window,
            cx,
        );
    }

    pub(crate) fn skip_plugins(&mut self, window: &mut Window, cx: &mut Context<Self>) {
        self.skip(false, window, cx);
    }

    pub(crate) fn plugins_settled(&self) -> bool {
        false
    }

    pub(crate) fn plugins_section(&mut self, cx: &mut Context<Self>) -> AnyElement {
        let ink = self.ink();
        let watch = self
            .plugins_step
            .watch
            .unwrap_or_else(|| self.context().setting(WATCH_KEY) == serde_json::Value::Bool(true));
        let watch_card = crate::platform::current(cx).is_mac().then(|| {
            let click = self.listen(cx, move |this, _, cx| {
                this.plugins_step.watch = Some(!watch);
                cx.notify();
            });
            div()
                .flex()
                .flex_col()
                .gap(px(space::M))
                .mt(px(space::L))
                .child(parts::option_check(
                    "onboarding-syba-watch",
                    Some(parts::card_symbol("eye", &ink)),
                    "Watch this whole Mac too",
                    watch,
                    false,
                    &ink,
                    click,
                ))
                .child(note(
                    "Checks what's on your screen, your email and your network for scams, in every app. macOS asks you first.",
                    &ink,
                ))
        });
        let cards: Vec<AnyElement> = Account::ALL
            .into_iter()
            .map(|account| {
                let click = self.listen(cx, move |this, _, cx| {
                    this.plugins_step.account = account;
                    cx.notify();
                });
                parts::option_check(
                    SharedString::from(account.id()),
                    Some(parts::card_symbol(account.icon(), &ink)),
                    account.title(),
                    self.plugins_step.account == account,
                    false,
                    &ink,
                    click,
                )
            })
            .collect();
        super::screens::section_layout(
            crate::i18n::t("Sign in or create your account"),
            None,
            vec![
                div()
                    .flex()
                    .flex_col()
                    .gap(px(space::M))
                    .children(cards)
                    .child(note(
                        "One account for SYBA's protection, your plan and sybainsurance.com. You sign in on sybainsurance.com, in a tab.",
                        &ink,
                    ))
                    .children(watch_card)
                    .into_any_element(),
            ],
            &ink,
        )
    }
}
