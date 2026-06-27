// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts@5.0.2/utils/cryptography/ECDSA.sol";
import "@openzeppelin/contracts@5.0.2/utils/cryptography/MessageHashUtils.sol";

/**
 * @title Hợp đồng quản lý chuỗi cung ứng thuốc
 * @dev Smart contract quản lý toàn bộ quy trình từ sản xuất, kiểm định, vận chuyển đến bán lẻ
 * @notice Tất cả các role đều phải active mới được phép thực hiện các chức năng tương ứng
 */
contract ChuoiCungUng {
    using ECDSA for bytes32;

    address public ChuSoHuu;
    Counters public counter;

    /**
     * @dev Các giai đoạn trong vòng đời của lô thuốc
     */
    enum GIAI_DOAN {
        DaTao,          // Lô thuốc vừa được tạo
        DaSanXuat,      // Đã sản xuất/thu hoạch
        DaKiemDinh,     // Đã qua kiểm định
        DangVanChuyen,  // Đang trong quá trình vận chuyển
        DaNhan,         // Nhà thuốc đã nhận hàng
        DaBan,          // Đã bán ra thị trường
        DaThuHoi,        // Đã thu hồi (không thể chuyển sang giai đoạn khác)
        DaHuy           // Đã hủy do nsx tạo nhầm hay sao đó
    }

    /**
     * @dev Bộ đếm các thực thể trong hệ thống
     */
    struct Counters {
        uint64 loThuoc;        // Đếm số lượng lô thuốc
        uint64 nhaSanXuat;     // Đếm số lượng nhà sản xuất
        uint64 donViKiemDinh;  // Đếm số lượng đơn vị kiểm định
        uint64 donViVanChuyen; // Đếm số lượng đơn vị vận chuyển
        uint64 nhaThuoc;       // Đếm số lượng nhà thuốc
    }

    /**
     * @dev Thông tin một lô thuốc
     */
    struct LoThuoc {
        uint64 id;             // ID duy nhất của lô thuốc
        string tenlothuoc;       
        uint256 nhaSanXuat;     // ID nhà sản xuất
        uint256 donViKiemDinh;  // ID đơn vị kiểm định
        uint256 donViVanChuyen; // ID đơn vị vận chuyển
        uint256 nhaThuoc;       // ID nhà thuốc nhận hàng
        GIAI_DOAN giaiDoan;     // Giai đoạn hiện tại của lô thuốc
    }

    /**
     * @dev Thông tin người tham gia hệ thống
     * @notice Bao gồm trạng thái active để quản lý role
     */
    struct NguoiThamGia {
        address diaChi;         // Địa chỉ ví
        uint64 id;             // ID duy nhất
        bool active;            // Trạng thái hoạt động của role
    }

    /**
     * @dev Lịch sử thay đổi trạng thái lô thuốc
     */
    struct LichSu {
        GIAI_DOAN giaiDoan;     // Giai đoạn sau khi cập nhật
        uint256 thoiGian;       // Thời gian cập nhật (timestamp)
        address nguoiCapNhat;   // Người thực hiện cập nhật
    }

    // ====================== ERRORS ======================

    error LotAlreadyCancelled();
    error NotOwner();
    error RoleAlreadyExists();
    error RoleNotFoundOrInactive();
    error InvalidRoleId();
    error RoleAlreadyActive();
    error InvalidInput();
    error InvalidSystemState();
    error Unauthorized();
    error InvalidSignature();
    error InvalidStageTransition();
    error LotAlreadyRecalled();
    error LotNotInValidStage();
    error PermissionDenied();
    error LotNotOwnedByCaller();
    error NotEnoughCharactersInReason();
    error InvalidRoleType();
    error LotNotInValidRecallStage();

    // ====================== MAPPING DỮ LIỆU ======================

    mapping(uint256 => LoThuoc) public cacLoThuoc;

    // Lưu trữ thông tin người tham gia theo loại
    mapping(uint256 => NguoiThamGia) public nhaSanXuats;
    mapping(uint256 => NguoiThamGia) public donViKiemDinhs;
    mapping(uint256 => NguoiThamGia) public donViVanChuyens;
    mapping(uint256 => NguoiThamGia) public nhaThuocs;

    // Mapping address -> ID để tra cứu nhanh
    mapping(address => uint256) public idNhaSanXuat;
    mapping(address => uint256) public idDonViKiemDinh;
    mapping(address => uint256) public idDonViVanChuyen;
    mapping(address => uint256) public idNhaThuoc;

    // ====================== MODIFIER ======================

    /**
     * @dev Modifier kiểm tra quyền sở hữu
     * @notice Chỉ chủ sở hữu hợp đồng mới được phép thực hiện
     */
    modifier chiChuSoHuu() {
        if (msg.sender != ChuSoHuu) revert NotOwner();
        _;
    }

    /**
     * @dev Modifier kiểm tra role nhà sản xuất active
     * @notice Chỉ nhà sản xuất active mới được phép thực hiện
     */
    modifier chiNhaSanXuatActive() {
        if (timNhaSanXuat(msg.sender) == 0) revert RoleNotFoundOrInactive();
        _;
    }

    /**
     * @dev Modifier kiểm tra role đơn vị kiểm định active
     * @notice Chỉ đơn vị kiểm định active mới được phép thực hiện
     */
    modifier chiDonViKiemDinhActive() {
        if (timDonViKiemDinh(msg.sender) == 0) revert RoleNotFoundOrInactive();
        _;
    }

    /**
     * @dev Modifier kiểm tra role đơn vị vận chuyển active
     * @notice Chỉ đơn vị vận chuyển active mới được phép thực hiện
     */
    modifier chiDonViVanChuyenActive() {
        if (timDonViVanChuyen(msg.sender) == 0) revert RoleNotFoundOrInactive();
        _;
    }

    /**
     * @dev Modifier kiểm tra role nhà thuốc active
     * @notice Chỉ nhà thuốc active mới được phép thực hiện
     */
    modifier chiNhaThuocActive() {
        if (timNhaThuoc(msg.sender) == 0) revert RoleNotFoundOrInactive();
        _;
    }

    // ====================== CONSTRUCTOR ======================

    /**
     * @dev Hàm khởi tạo
     * @notice Gán chủ sở hữu là địa chỉ triển khai hợp đồng
     */
    constructor() {
        ChuSoHuu = msg.sender;
    }

    // ====================== EVENTS ======================

    /**
     * @dev Sự kiện cập nhật trạng thái lô thuốc
     */
    event CapNhatTrangThai(
        uint64 idLoThuoc,
        GIAI_DOAN giaiDoan,
        address nguoiCapNhat,
        uint256 thoiGian,
        string ghiChu
    );

    /**
     * @dev Sự kiện thu hồi role
     */
    event RoleRevoked(
        address indexed wallet,  // Địa chỉ ví bị thu hồi
        string lyDo,             // Lý do thu hồi
        uint256 thoiGian          // Thời gian thu hồi
    );

    /**
     * @dev Sự kiện kích hoạt lại role
     */
    event RoleActivated(
        address indexed wallet,  // Địa chỉ ví được kích hoạt
        uint256 thoiGian          // Thời gian kích hoạt
    );

    /**
     * @dev Sự kiện thêm nhà sản xuất
     */
    event NhaSanXuatAdded(
        uint256 id,
        address indexed wallet,
        uint256 thoiGian
    );

    /**
     * @dev Sự kiện thêm đơn vị kiểm định
     */
    event DonViKiemDinhAdded(
        uint256 id,
        address indexed wallet,
        uint256 thoiGian
    );

    /**
     * @dev Sự kiện thêm đơn vị vận chuyển
     */
    event DonViVanChuyenAdded(
        uint256 id,
        address indexed wallet,
        uint256 thoiGian
    );

    /**
     * @dev Sự kiện thêm nhà thuốc
     */
    event NhaThuocAdded(
        uint256 id,
        address indexed wallet,
        uint256 thoiGian
    );

    // ====================== HÀM QUẢN LÝ NGƯỜI THAM GIA ======================

    /**
     * @dev Thêm nhà sản xuất vào hệ thống
     * @param _diaChi Địa chỉ ví của nhà sản xuất
     */
    function themNhaSanXuat(address _diaChi) public chiChuSoHuu {
        if (_diaChi == ChuSoHuu)
            revert PermissionDenied();
        if (idNhaSanXuat[_diaChi] != 0) 
            revert RoleAlreadyExists();
        counter.nhaSanXuat++;
        nhaSanXuats[counter.nhaSanXuat] = NguoiThamGia(_diaChi, counter.nhaSanXuat, true);
        idNhaSanXuat[_diaChi] = counter.nhaSanXuat;
        emit NhaSanXuatAdded(counter.nhaSanXuat, _diaChi, block.timestamp);
    }

    /**
     * @dev Thêm đơn vị kiểm định vào hệ thống
     * @param _diaChi Địa chỉ ví của đơn vị kiểm định
     */
    function themDonViKiemDinh(address _diaChi) public chiChuSoHuu {
        if (_diaChi == ChuSoHuu)
            revert PermissionDenied();
        if (
            idNhaSanXuat[_diaChi] != 0 ||
            idDonViKiemDinh[_diaChi] != 0 ||
            idDonViVanChuyen[_diaChi] != 0 ||
            idNhaThuoc[_diaChi] != 0
        ) revert RoleAlreadyExists();
        counter.donViKiemDinh++;
        donViKiemDinhs[counter.donViKiemDinh] = NguoiThamGia(_diaChi, counter.donViKiemDinh, true);
        idDonViKiemDinh[_diaChi] = counter.donViKiemDinh;
        emit DonViKiemDinhAdded(counter.donViKiemDinh, _diaChi, block.timestamp);
    }

    /**
     * @dev Thêm đơn vị vận chuyển vào hệ thống
     * @param _diaChi Địa chỉ ví của đơn vị vận chuyển
     */
    function themDonViVanChuyen(address _diaChi) public chiChuSoHuu {
        if (_diaChi == ChuSoHuu)
            revert PermissionDenied();
        if (idDonViVanChuyen[_diaChi] != 0) 
            revert RoleAlreadyExists();
        counter.donViVanChuyen++;
        donViVanChuyens[counter.donViVanChuyen] = NguoiThamGia(_diaChi, counter.donViVanChuyen, true);
        idDonViVanChuyen[_diaChi] = counter.donViVanChuyen;
        emit DonViVanChuyenAdded(counter.donViVanChuyen, _diaChi, block.timestamp);
    }

    /**
     * @dev Thêm nhà thuốc vào hệ thống
     * @param _diaChi Địa chỉ ví của nhà thuốc
     */
    function themNhaThuoc(address _diaChi) public chiChuSoHuu {
        if (_diaChi == ChuSoHuu)
            revert PermissionDenied();
        if (idNhaThuoc[_diaChi] != 0) 
            revert RoleAlreadyExists();
        counter.nhaThuoc++;
        nhaThuocs[counter.nhaThuoc] = NguoiThamGia(_diaChi, counter.nhaThuoc, true);
        idNhaThuoc[_diaChi] = counter.nhaThuoc;
        emit NhaThuocAdded(counter.nhaThuoc, _diaChi, block.timestamp);
    }

    // ====================== HÀM TÌM KIẾM ======================

    /**
     * @dev Tìm ID nhà sản xuất từ địa chỉ
     * @param _diaChi Địa chỉ ví cần tìm
     * @return ID của nhà sản xuất (0 nếu không tìm thấy hoặc role bị thu hồi)
     */
    function timNhaSanXuat(address _diaChi) private view returns (uint256) {
        uint256 id = idNhaSanXuat[_diaChi];
        if (id > 0 && nhaSanXuats[id].active) {
            return id;
        }
        return 0;
    }

    /**
     * @dev Tìm ID đơn vị kiểm định từ địa chỉ
     * @param _diaChi Địa chỉ ví cần tìm
     * @return ID của đơn vị kiểm định (0 nếu không tìm thấy hoặc role bị thu hồi)
     */
    function timDonViKiemDinh(address _diaChi) private view returns (uint256) {
        uint256 id = idDonViKiemDinh[_diaChi];
        if (id > 0 && donViKiemDinhs[id].active) {
            return id;
        }
        return 0;
    }

    /**
     * @dev Tìm ID đơn vị vận chuyển từ địa chỉ
     * @param _diaChi Địa chỉ ví cần tìm
     * @return ID của đơn vị vận chuyển (0 nếu không tìm thấy hoặc role bị thu hồi)
     */
    function timDonViVanChuyen(address _diaChi) private view returns (uint256) {
        uint256 id = idDonViVanChuyen[_diaChi];
        if (id > 0 && donViVanChuyens[id].active) {
            return id;
        }
        return 0;
    }

    /**
     * @dev Tìm ID nhà thuốc từ địa chỉ
     * @param _diaChi Địa chỉ ví cần tìm
     * @return ID của nhà thuốc (0 nếu không tìm thấy hoặc role bị thu hồi)
     */
    function timNhaThuoc(address _diaChi) private view returns (uint256) {
        uint256 id = idNhaThuoc[_diaChi];
        if (id > 0 && nhaThuocs[id].active) {
            return id;
        }
        return 0;
    }

    // ====================== HÀM QUẢN LÝ ROLE ======================

    /**
     * @dev Thu hồi role nhà sản xuất
     * @param _id ID của nhà sản xuất
     * @param _lyDo Lý do thu hồi
     */
    function thuHoiRoleNhaSanXuat(uint256 _id, string calldata _lyDo) public chiChuSoHuu {
        if (_id == 0 || _id > counter.nhaSanXuat) revert InvalidRoleId();
        if (!nhaSanXuats[_id].active) revert RoleAlreadyExists();
        if (bytes(_lyDo).length < 5) revert NotEnoughCharactersInReason();

        nhaSanXuats[_id].active = false;

        emit RoleRevoked(
            nhaSanXuats[_id].diaChi,
            _lyDo,
            block.timestamp
        );
    }

    /**
     * @dev Thu hồi role đơn vị kiểm định
     * @param _id ID của đơn vị kiểm định
     * @param _lyDo Lý do thu hồi
     */
    function thuHoiRoleDonViKiemDinh(uint256 _id, string calldata _lyDo) public chiChuSoHuu {
        if (_id == 0 || _id > counter.donViKiemDinh) revert InvalidRoleId();
        if (!donViKiemDinhs[_id].active) revert RoleAlreadyExists();
        if (bytes(_lyDo).length < 5) revert NotEnoughCharactersInReason();

        donViKiemDinhs[_id].active = false;

        emit RoleRevoked(
            donViKiemDinhs[_id].diaChi,
            _lyDo,
            block.timestamp
        );
    }

    /**
     * @dev Thu hồi role đơn vị vận chuyển
     * @param _id ID của đơn vị vận chuyển
     * @param _lyDo Lý do thu hồi
     */
    function thuHoiRoleDonViVanChuyen(uint256 _id, string calldata _lyDo) public chiChuSoHuu {
        if (_id == 0 || _id > counter.donViVanChuyen) revert InvalidRoleId();
        if (!donViVanChuyens[_id].active) revert RoleAlreadyExists();
        if (bytes(_lyDo).length < 5) revert NotEnoughCharactersInReason();

        donViVanChuyens[_id].active = false;

        emit RoleRevoked(
            donViVanChuyens[_id].diaChi,
            _lyDo,
            block.timestamp
        );
    }

    /**
     * @dev Thu hồi role nhà thuốc
     * @param _id ID của nhà thuốc
     * @param _lyDo Lý do thu hồi
     */
    function thuHoiRoleNhaThuoc(uint256 _id, string calldata _lyDo) public chiChuSoHuu {
        if (_id == 0 || _id > counter.nhaThuoc) revert InvalidRoleId();
        if (!nhaThuocs[_id].active) revert RoleAlreadyExists();
        if (bytes(_lyDo).length < 5) revert NotEnoughCharactersInReason();

        nhaThuocs[_id].active = false;

        emit RoleRevoked(
            nhaThuocs[_id].diaChi,
            _lyDo,
            block.timestamp
        );
    }

    /**
     * @dev Kích hoạt lại role nhà sản xuất
     * @param _id ID của nhà sản xuất
     */
    function kichHoatLaiRoleNhaSanXuat(uint256 _id) public chiChuSoHuu {
        if (_id == 0 || _id > counter.nhaSanXuat) revert InvalidRoleId();
        if (nhaSanXuats[_id].active) revert RoleAlreadyActive();

        nhaSanXuats[_id].active = true;

        emit RoleActivated(
            nhaSanXuats[_id].diaChi,
            block.timestamp
        );
    }

    /**
     * @dev Kích hoạt lại role đơn vị kiểm định
     * @param _id ID của đơn vị kiểm định
     */
    function kichHoatLaiRoleDonViKiemDinh(uint256 _id) public chiChuSoHuu {
        if (_id == 0 || _id > counter.donViKiemDinh) revert InvalidRoleId();
        if (donViKiemDinhs[_id].active) revert RoleAlreadyActive();

        donViKiemDinhs[_id].active = true;

        emit RoleActivated(
            donViKiemDinhs[_id].diaChi,
            block.timestamp
        );
    }

    /**
     * @dev Kích hoạt lại role đơn vị vận chuyển
     * @param _id ID của đơn vị vận chuyển
     */
    function kichHoatLaiRoleDonViVanChuyen(uint256 _id) public chiChuSoHuu {
        if (_id == 0 || _id > counter.donViVanChuyen) revert InvalidRoleId();
        if (donViVanChuyens[_id].active) revert RoleAlreadyActive();

        donViVanChuyens[_id].active = true;

        emit RoleActivated(
            donViVanChuyens[_id].diaChi,
            block.timestamp
        );
    }

    /**
     * @dev Kích hoạt lại role nhà thuốc
     * @param _id ID của nhà thuốc
     */
    function kichHoatLaiRoleNhaThuoc(uint256 _id) public chiChuSoHuu {
        if (_id == 0 || _id > counter.nhaThuoc) revert InvalidRoleId();
        if (nhaThuocs[_id].active) revert RoleAlreadyActive();

        nhaThuocs[_id].active = true;

        emit RoleActivated(
            nhaThuocs[_id].diaChi,
            block.timestamp
        );
    }

    // ====================== HÀM QUẢN LÝ LÔ THUỐC ======================
    /**
     * @dev Tạo lô thuốc mới (chỉ nhà sản xuất active mới được phép gọi)
     * @param tenlothuoc Tên lô thuốc
     */
    function taoLoThuoc(
    string calldata tenlothuoc
)
    public
    chiNhaSanXuatActive
{
    if (
        counter.nhaSanXuat == 0 ||
        counter.donViKiemDinh == 0 ||
        counter.donViVanChuyen == 0 ||
        counter.nhaThuoc == 0
    ) revert InvalidSystemState();

    counter.loThuoc++;

    uint64 idMoi = counter.loThuoc;

    cacLoThuoc[idMoi] = LoThuoc({
        id: idMoi,
        tenlothuoc: tenlothuoc,
        nhaSanXuat: timNhaSanXuat(msg.sender),
        donViKiemDinh: 0,
        donViVanChuyen: 0,
        nhaThuoc: 0,
        giaiDoan: GIAI_DOAN.DaTao
    });

    themLichSu(
        idMoi,
        GIAI_DOAN.DaTao,
        "Nha san xuat tao moi lo thuoc"
    );
}

    /**
     * @dev Cung cấp lô thuốc (chỉ nhà sản xuất active mới được phép gọi)
     * @param _idLoThuoc ID lô thuốc cần cập nhật
     */
    function Cungcaplothuoc(uint64 _idLoThuoc)
    public
    chiNhaSanXuatActive
{
    if (_idLoThuoc == 0 || _idLoThuoc > counter.loThuoc)
        revert InvalidInput();

    LoThuoc storage lo = cacLoThuoc[_idLoThuoc];

    if (lo.giaiDoan != GIAI_DOAN.DaTao)
        revert InvalidStageTransition();

    if (lo.nhaSanXuat != timNhaSanXuat(msg.sender))
        revert LotNotOwnedByCaller();

    lo.giaiDoan = GIAI_DOAN.DaSanXuat;

    themLichSu(
        _idLoThuoc,
        GIAI_DOAN.DaSanXuat,
        "Nha san xuat da cung cap"
    );
}

    /**
     * @dev Kiểm định lô thuốc (chỉ đơn vị kiểm định active mới được phép gọi)
     * @param _idLoThuoc ID lô thuốc cần kiểm định
     * @param _datTieuChuan Kết quả kiểm định (true: đạt, false: không đạt)
     * @param _chuKySo Chữ ký số xác nhận kiểm định
     */
    function kiemDinhLoThuoc(
    uint64 _idLoThuoc,
    bool _datTieuChuan,
    bytes memory _chuKySo
) public chiDonViKiemDinhActive
{
    if (_idLoThuoc == 0 || _idLoThuoc > counter.loThuoc) revert InvalidInput();
        LoThuoc storage lo = cacLoThuoc[_idLoThuoc];

    if (lo.giaiDoan != GIAI_DOAN.DaSanXuat) revert InvalidStageTransition();

    bytes32 messageHash = keccak256(abi.encode(_idLoThuoc,_datTieuChuan));
    bytes32 ethSignedMessageHash = MessageHashUtils.toEthSignedMessageHash(messageHash);
    address nguoiKy = ECDSA.recover(ethSignedMessageHash,_chuKySo);

    if (nguoiKy != msg.sender) revert InvalidSignature();

    uint256 idDVKD = timDonViKiemDinh(nguoiKy);

    if (idDVKD == 0) revert PermissionDenied();

    lo.donViKiemDinh = idDVKD;

    if (_datTieuChuan) {
        lo.giaiDoan = GIAI_DOAN.DaKiemDinh;

        themLichSu(
            _idLoThuoc,
            GIAI_DOAN.DaKiemDinh,
            "Lo hang dat tieu chuan kiem dinh"
        );
    } else {
        lo.giaiDoan = GIAI_DOAN.DaThuHoi;

        themLichSu(
            _idLoThuoc,
            GIAI_DOAN.DaThuHoi,
            "Lo hang khong dat tieu chuan kiem dinh"
        );
    }
}

    /**
     * @dev Vận chuyển lô thuốc (chỉ đơn vị vận chuyển active mới được phép gọi)
     * @param _idLoThuoc ID lô thuốc cần vận chuyển
     */
    function vanChuyenLoThuoc(uint64 _idLoThuoc)
    public
    chiDonViVanChuyenActive
{
    if (_idLoThuoc == 0 || _idLoThuoc > counter.loThuoc)
        revert InvalidInput();

    LoThuoc storage lo = cacLoThuoc[_idLoThuoc];

    if (lo.giaiDoan != GIAI_DOAN.DaKiemDinh)
        revert InvalidStageTransition();

    lo.donViVanChuyen = timDonViVanChuyen(msg.sender);
    lo.giaiDoan = GIAI_DOAN.DangVanChuyen;

    themLichSu(
        _idLoThuoc,
        GIAI_DOAN.DangVanChuyen,
        "Don vi van chuyen tiep nhan hang"
    );
}
    //
    //@dev Nhà thuốc nhận hàng (chỉ đơn vị vận chuyển active mới được phép gọi)
    //@param _idLoThuoc ID lô thuốc cần nhận

    function nhaThuocNhanHang(uint64 _idLoThuoc)
    public
    chiNhaThuocActive
{
    if (_idLoThuoc == 0 || _idLoThuoc > counter.loThuoc)
        revert InvalidInput();

    LoThuoc storage lo = cacLoThuoc[_idLoThuoc];

    if (lo.giaiDoan != GIAI_DOAN.DangVanChuyen)
        revert InvalidStageTransition();

    lo.nhaThuoc = timNhaThuoc(msg.sender);
    lo.giaiDoan = GIAI_DOAN.DaNhan;

    themLichSu(
        _idLoThuoc,
        GIAI_DOAN.DaNhan,
        "Nha thuoc da nhan hang thanh cong"
    );
}

    /**
     * @dev Nhà thuốc bán lô thuốc (chỉ nhà thuốc active mới được phép gọi)
     * @param _idLoThuoc ID lô thuốc cần bán
     */
    function banHang(uint64 _idLoThuoc) public chiNhaThuocActive {
    if (_idLoThuoc == 0 || _idLoThuoc > counter.loThuoc)
        revert InvalidInput();

    LoThuoc storage lo = cacLoThuoc[_idLoThuoc];
    uint256 nhaThuocId = timNhaThuoc(msg.sender);
    if (lo.giaiDoan != GIAI_DOAN.DaNhan)
        revert InvalidStageTransition();

    if (nhaThuocId != lo.nhaThuoc)
        revert PermissionDenied();

    lo.giaiDoan = GIAI_DOAN.DaBan;

    themLichSu(
        _idLoThuoc,
        GIAI_DOAN.DaBan,
        "Nha thuoc da xuat kho ban ra thi truong"
    );
}

    /**
     * @dev Thu hồi lô thuốc khẩn cấp
     * @param _idLoThuoc ID lô thuốc cần thu hồi
     * @param _lyDo Lý do thu hồi
     * @param _chuKySo Chữ ký số xác nhận thu hồi
     */
    function thuHoiLoThuoc(
        uint64 _idLoThuoc,
        string calldata _lyDo,
        bytes memory _chuKySo
    ) public {
        LoThuoc storage lo = cacLoThuoc[_idLoThuoc];
        if (_idLoThuoc == 0 || _idLoThuoc > counter.loThuoc) revert InvalidInput();
        if (
            lo.giaiDoan != GIAI_DOAN.DaSanXuat &&
            lo.giaiDoan != GIAI_DOAN.DaKiemDinh &&
            lo.giaiDoan != GIAI_DOAN.DangVanChuyen &&
            lo.giaiDoan != GIAI_DOAN.DaNhan &&
            lo.giaiDoan != GIAI_DOAN.DaBan
        ) revert LotNotInValidRecallStage();
        if (lo.giaiDoan == GIAI_DOAN.DaThuHoi) revert LotAlreadyRecalled();
        if (bytes(_lyDo).length < 10) revert NotEnoughCharactersInReason();

        bytes32 messageHash = keccak256(abi.encode(_idLoThuoc, _lyDo));
        bytes32 ethSignedMessageHash = MessageHashUtils.toEthSignedMessageHash(messageHash);

        address nguoiKy = ECDSA.recover(ethSignedMessageHash, _chuKySo);
        if (nguoiKy != msg.sender) revert InvalidSignature();

        bool coQuyen = false;

uint256 idNSX = timNhaSanXuat(msg.sender);

if (
    idNSX > 0 &&
    lo.nhaSanXuat == idNSX &&
    lo.giaiDoan == GIAI_DOAN.DaSanXuat
) {
    coQuyen = true;
}

uint256 idDVKD = timDonViKiemDinh(msg.sender);

if (
    idDVKD > 0 &&
    lo.donViKiemDinh == idDVKD &&
    lo.giaiDoan == GIAI_DOAN.DaKiemDinh
) {
    coQuyen = true;
}


uint256 idDVVC = timDonViVanChuyen(msg.sender);

if (
    idDVVC > 0 &&
    lo.donViVanChuyen == idDVVC &&
    lo.giaiDoan == GIAI_DOAN.DangVanChuyen
) {
    coQuyen = true;
}

uint256 idNhaThuoc = timNhaThuoc(msg.sender);

if (
    idNhaThuoc > 0 &&
    lo.nhaThuoc == idNhaThuoc &&
    (lo.giaiDoan == GIAI_DOAN.DaNhan || lo.giaiDoan == GIAI_DOAN.DaBan)
) {
    coQuyen = true;
}

if (!coQuyen)
    revert PermissionDenied();
        lo.giaiDoan = GIAI_DOAN.DaThuHoi;

        themLichSu(_idLoThuoc, GIAI_DOAN.DaThuHoi, _lyDo);
    }

    // ====================== HÀM QUẢN LÝ LỊCH SỬ ======================

    /**
     * @dev Thêm bản ghi lịch sử
     * @param _idLoThuoc ID lô thuốc
     * @param _giaiDoan Giai đoạn mới
     * @param _ghiChu Ghi chú chi tiết
     */
    function themLichSu(uint64 _idLoThuoc, GIAI_DOAN _giaiDoan, string memory _ghiChu) internal {
            LichSu({
                giaiDoan: _giaiDoan,
                thoiGian: block.timestamp,
                nguoiCapNhat: msg.sender
            });

        emit CapNhatTrangThai(uint64(_idLoThuoc), _giaiDoan, msg.sender, block.timestamp, _ghiChu);
    }
    
    // Hàm hủy lô
    function huyLoThuoc(
    uint64 _idLoThuoc,
    string calldata _lyDo
) public chiNhaSanXuatActive
{
    if (_idLoThuoc == 0 || _idLoThuoc > counter.loThuoc)
        revert InvalidInput();

    LoThuoc storage lo = cacLoThuoc[_idLoThuoc];

    if (lo.giaiDoan != GIAI_DOAN.DaTao)
        revert InvalidStageTransition();

    if (lo.nhaSanXuat != timNhaSanXuat(msg.sender))
        revert LotNotOwnedByCaller();

    if (bytes(_lyDo).length < 5)
        revert NotEnoughCharactersInReason();

    lo.giaiDoan = GIAI_DOAN.DaHuy;

    themLichSu(
        _idLoThuoc,
        GIAI_DOAN.DaHuy,
        _lyDo
    );
}
}