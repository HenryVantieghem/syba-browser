//! Keeps AI agents and other programs out while a bank, payment, password, health or government site is open.
//! A program that controls the browser reaches every tab over one connection, and the engine can't narrow that
//! connection to some sites. So the two are never live together: opening such a site ends the connection, and no new
//! one is given out until the site is closed. On by default; Settings › General › Protection turns it off.
use ardia_state::BrowserState;
use ardia_state::windows::ToastKind;

use crate::coordinator::AppCoordinator;
use crate::ipc::ControlError;

/// A site and everything below it. Written by hand from each service's own public address.
const SITES: &[&str] = &[
    // Banks
    "ally.com", "americanexpress.com", "argenta.be", "bankofamerica.com", "barclays.co.uk", "belfius.be",
    "bnpparibasfortis.be", "capitalone.com", "chase.com", "citi.com", "discover.com", "fidelity.com", "hsbc.com",
    "ing.be", "ing.nl", "kbc.be", "lloydsbank.co.uk", "monzo.com", "n26.com", "navyfederal.org", "pnc.com",
    "rabobank.nl", "regions.com", "revolut.com", "robinhood.com", "schwab.com", "td.com", "truist.com", "usaa.com",
    "usbank.com", "vanguard.com", "wellsfargo.com",
    // Payments and money
    "binance.com", "cash.app", "coinbase.com", "kraken.com", "pay.google.com", "payconiq.com", "paypal.com",
    "venmo.com", "wise.com", "zellepay.com",
    // Passwords and the accounts that reset them
    "1password.com", "1password.eu", "account.apple.com", "account.microsoft.com", "accounts.google.com",
    "appleid.apple.com", "bitwarden.com", "dashlane.com", "keepersecurity.com", "lastpass.com",
    "myaccount.google.com", "passwords.google.com", "proton.me",
    // Health
    "healthcare.gov", "masante.belgique.be", "medicare.gov", "mychart.org", "mygezondheid.belgie.be", "mychart.com",
    // Government
    "csam.be", "id.me", "irs.gov", "itsme-id.com", "login.gov", "myminfin.be", "ssa.gov",
];

/// Words that mark online banking or a patient portal wherever they stand in the host name.
const MARKS: &[&str] = &["creditunion", "ebanking", "mychart", "netbanking", "onlinebanking"];

fn guarded(address: &str) -> Option<String> {
    let url = url::Url::parse(address).ok()?;
    if !matches!(url.scheme(), "http" | "https") {
        return None;
    }
    let host = url.host_str()?.trim_end_matches('.').to_ascii_lowercase();
    let below = |site: &&str| host.strip_suffix(*site).is_some_and(|rest| rest.is_empty() || rest.ends_with('.'));
    let hit = SITES.iter().any(|site| below(&site))
        || host.ends_with(".bank")
        || MARKS.iter().any(|mark| host.contains(mark));
    hit.then(|| host.strip_prefix("www.").map(str::to_owned).unwrap_or(host))
}

impl AppCoordinator {
    fn guarded_site_open(&self, state: &BrowserState) -> Option<String> {
        if !state.settings.syba_agent_guard {
            return None;
        }
        state
            .tabs
            .iter()
            .filter(|(id, _)| self.engine_tab(id).is_some())
            .find_map(|(_, tab)| guarded(&tab.url))
    }

    /// No program gets a connection to the pages while a guarded site is open.
    pub(crate) fn syba_admits_program(&self, method: &str) -> Result<(), ControlError> {
        if method != crate::control_methods::DEVTOOLS_ENDPOINT {
            return Ok(());
        }
        match self.guarded_site_open(&self.store().snapshot()) {
            None => Ok(()),
            Some(site) => Err(ControlError::new(
                "refused",
                format!(
                    "SYBA keeps AI agents and other programs out while {site} is open. Close that tab and try again. \
                     Only the person using SYBA should change this, in Settings › General › Protection."
                ),
            )),
        }
    }

    /// Called for each new address and each new program connection.
    pub(crate) fn syba_guard_agents(&self, opened: Option<&str>) {
        let state = self.store().snapshot();
        if !state.settings.syba_agent_guard || !self.program_control_view().connected {
            return;
        }
        let Some(site) = opened.and_then(guarded).or_else(|| self.guarded_site_open(&state)) else {
            return;
        };
        let me = self.weak();
        self.spawn(async move {
            let Some(me) = me.upgrade() else { return };
            if !me.program_control_on() {
                return;
            }
            log::info!("[agents] control ended: a guarded site is open");
            me.stop_program_control_now();
            me.notify(
                ToastKind::Error,
                format!("SYBA stopped the program controlling your tabs, because {site} is open"),
            );
        });
    }
}

#[cfg(test)]
mod tests {
    use super::guarded;

    #[test]
    fn money_password_health_and_government_sites_are_guarded_and_lookalikes_are_not() {
        for address in [
            "https://chase.com/",
            "https://secure.chase.com/web/auth",
            "https://WWW.PayPal.com./signin",
            "https://mychart.examplehospital.org/",
            "https://first.bank/login",
        ] {
            assert!(guarded(address).is_some(), "{address}");
        }
        for address in [
            "https://purchase.com/",
            "https://chase.com.example.org/",
            "https://example.org/?next=https://chase.com/",
            "https://foodbank.org/",
            "syba://settings",
            "",
        ] {
            assert_eq!(guarded(address), None, "{address}");
        }
    }
}
