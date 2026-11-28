<div id="lister" style="font-size: large; float: right;">
    <a href="/show/listing/findmymac/findmymac" title="List">
        <i class="btn btn-default tab-btn fa fa-list-alt"></i>
    </a>
</div>
<h2><i class="fa fa-location-arrow"></i> <span data-i18n="findmymac.title"></span></h2>
  
<div id="findmymac-msg" data-i18n="listing.loading" class="col-lg-12 text-center"></div>

<div id="findmymac-view" class="row hide">
  <div class="col-md-4">
    <table id="findmymac-table" class="table table-striped">
      <tr>
      </tr>
    </table>
  </div>
</div>

<script>
$(document).on('appReady', function(e, lang) {

  // Get findmymac data
  $.getJSON( appUrl + '/module/findmymac/get_data/' + serialNumber, function( data ) {
    if( !data || Object.keys(data).length === 0 ){
      $('#findmymac-msg').text(i18n.t('findmymac.not_found'));
      $('#findmymac-cnt').empty().hide()
          .removeClass('alert-success alert-warning alert-danger alert-info')
          .removeAttr('data-mr-badge-pending')
          .attr('data-mr-badge-from-tab', '1');
    }
    else{
      // Hide
      $('#findmymac-msg').text('');
      $('#findmymac-view').removeClass('hide');

        // Add data
        for (var key in data) {
            if (key == "serial_number" || key == "id" || key == ""){
                continue;
            }

            if (key == "status"){
                // Show-menu badge: Enabled=success, Disabled=danger
                var st = String(data.status || '');
                var stLower = st.toLowerCase();
                var stClass = 'alert-info';
                if (stLower === 'enabled' || stLower === 'on') {
                    stClass = 'alert-success';
                } else if (stLower === 'disabled' || stLower === 'off') {
                    stClass = 'alert-danger';
                }
                $('#findmymac-cnt')
                    .text(st)
                    .removeClass('alert-success alert-warning alert-danger alert-info')
                    .addClass(stClass)
                    .removeAttr('data-mr-badge-pending')
                    .attr('data-mr-badge-from-tab', '1')
                    .css('display', '');
            }

            if (data[key] == "" || data[key] == null){
                continue;
            }

            if (key == "add_time" && data[key] > 1){
                // Format date enabled
                var date = new Date(data[key] * 1000);
                data[key] = moment(date).format('llll');
            }

            $('#findmymac-table tbody').append(
                $('<tr/>').append(
                    $('<th/>').text(i18n.t("findmymac.listing."+key)),
                    $('<td/>').text(data[key])
                )
            )
        }
    }

  }).fail(function() {
      $('#findmymac-msg').text(i18n.t('error.loading'));
      $('#findmymac-cnt')
          .text('?')
          .removeClass('alert-success alert-warning alert-danger alert-info')
          .addClass('alert-warning')
          .removeAttr('data-mr-badge-pending data-mr-badge-from-tab')
          
          .css('display', '');
  });
});

</script>
