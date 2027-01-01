//! `tuna-ext-tailscale`: Tailscale in Quick Settings
//! (`ohio_extensions::tailscale`, extensions/README.md).

use ohio_extensions::tailscale::{run, Desktop, LocalApi, ID};
use tuna_extension::sdk::Extension;

fn main() -> std::io::Result<()> {
    let ext = Extension::connect(ID)?;
    let user = std::env::var("USER").unwrap_or_default();
    run(ext, &LocalApi::from_env(), &user, &Desktop::from_env())
}
