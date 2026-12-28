# shellcheck shell=bash
# shellcheck disable=SC2154  # kernelver comes from run-module.sh
# gnome-build-meta generate-initramfs module (sourced by run-module.sh), added
# by elements/x13s/initramfs-module.bst: what a ThinkPad X13s needs to show the
# passphrase prompt and reach the root filesystem. The lists follow
# postmarketOS's device-lenovo-21bx.

# Names that are built into the kernel resolve to no file and are skipped.
MODULES_BY_NAME=(
    nvme phy_qcom_qmp_pcie pcie_qcom
    msm dispcc_sc8280xp gpucc_sc8280xp panel_edp phy_qcom_edp
    pwm_bl leds_qcom_lpg leds_gpio
    i2c_qcom_geni i2c_hid_of i2c_hid_of_elan hid_generic hid_multitouch
    dwc3 dwc3_qcom phy_qcom_qmp_combo phy_qcom_qmp_usb phy_qcom_snps_femto_v2
    gpio_sbu_mux pmic_glink pmic_glink_altmode qcom_q6v5_pas qrtr_smd
    qcom_pm8008 qcom_pm8008_regulator usb_storage uas
)

FIRMWARE=(
    qcom/a660_gmu.bin
    qcom/a660_sqe.fw
    qcom/sc8280xp/LENOVO/21BX/qcdxkmsuc8280.mbn
    qcom/sc8280xp/LENOVO/21BX/qcadsp8280.mbn
    qcom/sc8280xp/LENOVO/21BX/adspr.jsn
    qcom/sc8280xp/LENOVO/21BX/adspua.jsn
    qcom/sc8280xp/LENOVO/21BX/battmgr.jsn
    qcom/sc8280xp/LENOVO/21BX/qccdsp8280.mbn
    qcom/sc8280xp/LENOVO/21BX/cdspr.jsn
)

install() {
    for name in "${MODULES_BY_NAME[@]}"; do
        for path in $(modinfo -k "${kernelver}" -b /usr -n "${name}" 2>/dev/null); do
            case "${path}" in
                /*) install_file "${path}" ;;
            esac
        done
    done

    for name in "${FIRMWARE[@]}"; do
        for path in "/usr/lib/firmware/${name}"{,.xz,.zst}; do
            if [ -e "${path}" ]; then
                install_file "${path}"
            fi
        done
    done
}
